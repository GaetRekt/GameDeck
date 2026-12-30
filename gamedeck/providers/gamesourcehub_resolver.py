"""GameSourceHub runtime download-resolver bridge (v0.1.121+).

Resolver URIs are metadata until the user actually starts an install.  GameDeck asks
GameSourceHub for a short-lived HTTPS target at that moment, keeps request secrets in
memory only, and still builds/owns the aria2 invocation itself.
"""
from __future__ import annotations

import hashlib
import re
import time
import urllib.error
import urllib.parse
from pathlib import Path

from ..core.direct_hoster import can_resolve_known_hoster
from ..core.runtime_metrics import observed
from .gsh_resolution_observation import resolver_fetch, public_browser_progress
from ..core.secure_fetch import fetch_json_request
from .gamesourcehub_readiness import as_runtime_uri, contract_version, method_rank, readiness, requires_runtime_resolution, route_reason
from .manager_shared import GSH_CLIENT_HEADERS
from .gsh_resolution_guard import ResolutionError as GameSourceHubLinkError, check_verdict, required_targets, failure, delay, retry_seconds, apply_package, target_ready
from .gsh_target_context import context as target_context, cookie_header as scoped_cookies
from .gsh_client_resolution import can_delegate, own_flow_after_interaction
from ..core.gsh_api_diagnostics import operation
from ..core.i18n import tr


GSH_RESOLUTION_SCHEMA = 'gamesourcehub-download-resolution-v1'
_ALLOWED_HEADERS = {'user-agent', 'cookie', 'referer', 'authorization'}
_RESOLVER_KINDS = {'resolver', 'resolver-only'}
# Every runtime resolver type published by GameSourceHub >= 0.1.143/0.1.155.
# Containers/site actions are recognised from the URL itself; ``hoster``/``aria2`` are
# accepted only when GameSourceHub explicitly declared them on the URI.
_CONTAINER_TYPES = ('pearcrypt', 'filecrypt', 'ankergames', 'zovo', 'appnetica')
_DECLARED_ONLY_TYPES = ('hoster', 'aria2')
_FILECRYPT_SUFFIXES = ('filecrypt.cc', 'filecrypt.co', 'filecrypt.to', 'filecrypt.org', 'filecrypt.is')
_ANKER_FRAGMENT = re.compile(r'(?:^|&)download-resolver-\d{1,12}(?:$|&)')
_CONTROL = re.compile(r'[\x00-\x20\x7f]')
RESOLVE_TIMEOUT_SECONDS = 90  # PearCrypt may start Chromium server-side, then probe targets


def _https_url(value, limit=8192):
    raw=str(value or '').strip()
    if not raw or len(raw)>limit or _CONTROL.search(raw):return ''
    try:p=urllib.parse.urlsplit(raw)
    except ValueError:return ''
    if p.scheme.casefold()!='https' or not p.hostname or p.username is not None or p.password is not None:return ''
    return raw


def _appnetica_record_query(query):
    if not query:return True
    try:pairs=urllib.parse.parse_qsl(query,keep_blank_values=True,strict_parsing=True)
    except ValueError:return False
    return len(pairs)==1 and pairs[0][0]=='game' and bool(re.fullmatch(r'[A-Za-z0-9_-]{1,128}',pairs[0][1]))


def _url_resolver_type(raw):
    """Resolver type implied by the URL itself (containers and site actions)."""
    p=urllib.parse.urlsplit(raw);host=(p.hostname or '').casefold().removeprefix('www.');path=(p.path or '').casefold()
    if (p.hostname or '').casefold()=='appnetica.com' and _appnetica_record_query(p.query) and not p.fragment and re.fullmatch(r'/file/[A-Za-z0-9_-]{1,128}/?',p.path):
        try:port=p.port
        except ValueError:return ''
        if port in (None,443):return 'appnetica'
    if host=='pearcrypt.lol' and path.startswith('/container/'):return 'pearcrypt'
    if any(host==x or host.endswith('.'+x) for x in _FILECRYPT_SUFFIXES) and path.startswith('/container/'):return 'filecrypt'
    if host=='ankergames.net' and path.startswith('/game/') and _ANKER_FRAGMENT.search(p.fragment or ''):return 'ankergames'
    if host in {'zovo.to','www.zovo.to'}:return 'zovo'
    return ''


def _resolver_target(selected,fallback_url=''):
    """(url, resolver type) GameDeck may send to GameSourceHub, or ('','') if refused.

    The URL decides containers/site actions (a look-alike URL can never borrow a
    container type). Plain hoster pages / unvalidated direct links are accepted only
    when GameSourceHub itself declared ``resolver_type`` hoster/aria2 on the URI.
    """
    selected=selected if isinstance(selected,dict) else {}
    raw=_https_url(selected.get('url') or fallback_url)
    if not raw:return '',''
    implied=_url_resolver_type(raw)
    declared=str(selected.get('resolver_type') or selected.get('runtime_resolver_type') or selected.get('resolver') or '').strip().casefold()
    if implied:
        if declared and declared in _CONTAINER_TYPES and declared!=implied:return '',''
        return raw,implied
    if declared in _CONTAINER_TYPES:return '',''  # declared container on a foreign URL
    if declared in _DECLARED_ONLY_TYPES:return raw,declared
    return '',''




def _resolve_endpoint(value,base_url=''):
    candidate=str(value or '').strip()
    if candidate and base_url:
        try:candidate=urllib.parse.urljoin(str(base_url),candidate)
        except ValueError:return ''
    raw=_https_url(candidate,2048)
    if not raw:return ''
    p=urllib.parse.urlsplit(raw);path=(p.path or '').rstrip('/')
    if path.endswith('/api/download-resolver/resolve'):return raw
    if path.endswith('/api/download-resolver/capabilities'):
        return urllib.parse.urlunsplit((p.scheme,p.netloc,path[:-len('capabilities')]+'resolve','',''))
    if path.endswith('/api'):path += '/download-resolver/resolve'
    else:path='/api/download-resolver/resolve'
    return urllib.parse.urlunsplit((p.scheme,p.netloc,path,'',''))


def _capabilities_endpoint(resolve_url):
    return str(resolve_url).rsplit('/resolve',1)[0]+'/capabilities'


RESOLVER_POLICIES=('fallback','prefer_remote','remote_only')
_ADVERTISEMENT_KEYS=('runtimeResolver','runtime_resolver','downloadResolver','download_resolver','resolver')


def _advertisement_rows(doc):
    catalog_set=doc.get('catalogSet') if isinstance(doc.get('catalogSet'),dict) else {}
    rows=[]
    for key in _ADVERTISEMENT_KEYS:
        row=doc.get(key) if isinstance(doc.get(key),dict) else catalog_set.get(key)
        if isinstance(row,dict):rows.append(row)
    return rows


def manifest_resolver_meta(doc,base_url=''):
    """Resolver advertised by a catalogue (GameSourceHub 0.1.162+ and older layouts).

    GameSourceHub writes ``runtimeResolver`` in camelCase (``resolveUrl``,
    ``baseUrl``, ``contractVersion``, ``policy``, ``auth.mode``). An earlier version only looked for
    snake_case keys, so a real 0.1.163 catalogue advertised nothing to GameDeck.
    """
    if not isinstance(doc,dict):return {}
    rows=_advertisement_rows(doc)
    candidates=[doc.get('download_resolver_url'),doc.get('resolver_url')]
    for row in rows:
        candidates += [row.get('resolveUrl'),row.get('resolve_url'),row.get('resolve'),row.get('href'),row.get('url'),
                       row.get('baseUrl'),row.get('base_url')]
    endpoint=next((e for e in (_resolve_endpoint(x,base_url) for x in candidates if isinstance(x,str) and x.strip()) if e),'')
    out={'resolver_url':endpoint,'runtime_resolver_url':endpoint} if endpoint else {}
    version=contract_version(doc,*rows)
    if version:out['download_contract_version']=version
    if endpoint:
        policy=next((str(r.get('policy') or '').strip().casefold() for r in rows if str(r.get('policy') or '').strip().casefold() in RESOLVER_POLICIES),'')
        if policy:out['resolver_policy']=policy
        auth=next((str((r.get('auth') or {}).get('mode') or '').strip().casefold()[:16] for r in rows if isinstance(r.get('auth'),dict)),'')
        if auth:out['resolver_auth']=auth
    return out


def v121_metadata(item,extra):
    """Fields added by recent GameSourceHub identity/capability passes (v0.1.121-v0.1.141+)."""
    def text(key,limit=256):return str(item.get(key) if item.get(key) not in (None,'') else extra.get(key) or '').strip()[:limit]
    def boolean(key):
        value=item.get(key) if isinstance(item.get(key),bool) else extra.get(key)
        return value if isinstance(value,bool) else None
    components=item.get('composite_components') if isinstance(item.get('composite_components'),list) else extra.get('composite_components')
    safe_components=[]
    for value in components if isinstance(components,list) else []:
        if isinstance(value,str):
            value=value.strip()[:256]
            if value:safe_components.append(value)
        elif isinstance(value,dict):
            row={}
            for key in ('identity','canonical_game_id','canonical_title','steam_appid','title','role'):
                if value.get(key) not in (None,''):row[key]=str(value.get(key)).strip()[:256]
            if row:safe_components.append(row)
        if len(safe_components)>=32:break
    out={
        'content_role':text('content_role',64),'identity_class':text('identity_class',64),
        'identity_class_reason':text('identity_class_reason',256),'base_game_identity':text('base_game_identity'),
        'mod_identity':text('mod_identity'),'auxiliary_identity':text('auxiliary_identity'),
        'online_fix_available':boolean('online_fix_available'),'includes_base_game':boolean('includes_base_game'),
        'requires_base_game':boolean('requires_base_game'),'composite_components':safe_components,
    }
    play=online_play(item,extra)
    if play:out['online_play']=play
    out.update(release_observations(item,extra))
    return {k:v for k,v in out.items() if v not in (None,'',[])}


_FIXES,_MODES={'online_fix','lan_fix'},{'online','lan','coop','multiplayer'}


def online_play(item,extra):
    """What the release itself declares of playing online (GameSourceHub 0.1.433, answer to the Ravenswatch report
    ): `coop`/`multiplayer` describe the game, copied on every release of it; `onlinePlay.releaseDeclared` says
    the release carries a network fix or announces online play in its title. A declaration, never a verified session."""
    raw=item.get('onlinePlay') if isinstance(item.get('onlinePlay'),dict) else extra.get('onlinePlay') if isinstance(extra.get('onlinePlay'),dict) else None
    if raw is not None:
        declared=raw.get('releaseDeclared');fix=raw.get('networkFix')
        modes=[m for m in raw.get('declaredModes') or [] if m in _MODES][:4] if isinstance(raw.get('declaredModes'),list) else []
        kinds=[str(e.get('type') if isinstance(e,dict) else e)[:40] for e in raw.get('evidence') or []][:6] if isinstance(raw.get('evidence'),list) else []
    else:
        declared=item.get('online_play_declared') if isinstance(item.get('online_play_declared'),bool) else extra.get('online_play_declared')
        fix='online_fix' if item.get('online_fix_available') is True else None
        ev=item.get('online_play_evidence') or extra.get('online_play_evidence');modes=[]
        kinds=[str(e)[:40] for e in ev][:6] if isinstance(ev,list) else []
    if not isinstance(declared,bool):return None
    version=online_version(raw.get('onlineVersion') if raw is not None else None)
    return {'declared':declared,**({'online_version':version} if version else {}),**({'network_fix':fix} if fix in _FIXES else {}),**({'modes':modes} if modes else {}),**({'evidence':kinds} if kinds else {})}


def online_version(raw):
    """The version the online game expects, and whether this release is behind it."""
    if not isinstance(raw,dict):return None
    expected=str(raw.get('expectedVersion') or '').strip()[:32]
    if not expected:return None
    return {'expected':expected,'declared':str(raw.get('declaredVersion') or '').strip()[:32],
            'behind':raw.get('behind') if isinstance(raw.get('behind'),bool) else None}


_OBSERVED={'payloadIncomplete':'payload_incomplete','declaredVersionContradicted':'declared_version_contradicted',
           'onlineVersionMismatch':'online_version_mismatch'}


def release_observations(item,extra):
    """What clients reported of a release (never verified), and what its size means."""
    out={}
    summary=item.get('clientObservationSummary') if isinstance(item.get('clientObservationSummary'),dict) else extra.get('clientObservationSummary')
    if isinstance(summary,dict):
        seen=sorted(name for key,name in _OBSERVED.items() if summary.get(key) is True)
        if seen:out['client_observations']=seen
    meaning=item.get('sizeMeaning') if item.get('sizeMeaning') is not None else extra.get('sizeMeaning')
    if meaning in ('minimum_selective_repack_size','declared_release_size'):out['size_meaning']=meaning
    sizes=item.get('sizes') if isinstance(item.get('sizes'),dict) else extra.get('sizes')
    full=sizes.get('fullDownloadBytes') if isinstance(sizes,dict) else None
    if type(full) is int and full>0:out['size_full_bytes']=full
    return out


_TYPE_LABELS={'pearcrypt':'PearCrypt','filecrypt':'FileCrypt','ankergames':'AnkerGames','zovo':'Zovo'}


def order_methods(immediate,resolvers):
    """Install methods GameDeck can start right away first, click-time resolvers last.

    an earlier version listed resolver methods first, so the first/default method was the slowest
    and least reliable one even when a torrent or a READY direct link existed. Among
    direct links, GameSourceHub-validated (READY) ones precede unvalidated ones.
    Among click-time resolvers in the same state, the hoster decides: see gsh_method_hosters.
    """
    from .gsh_method_hosters import hoster_tier
    def rank(method):
        resolver=str(method.get('kind') or '').casefold() in _RESOLVER_KINDS
        return (method_rank(method),1+hoster_tier(method) if resolver else 0)
    return sorted([*immediate,*resolvers],key=rank)


def with_runtime_multipart(base,row,singles):
    """A split archive on hoster pages is one method per hoster, not one per volume."""
    from .gamesourcehub_runtime_multipart import runtime_multipart_variants
    multipart,covered=runtime_multipart_variants(base,row)
    return [m for m in singles if str(m.get('url') or '') not in covered]+multipart


def resolver_method_variants(base,row):
    out=[];base_id=str(row.get('id') or '')
    for selected in row.get('download_uris') or []:
        if not isinstance(selected,dict) or not requires_runtime_resolution(selected,row.get('download_contract_version')):continue
        selected=as_runtime_uri(selected,row.get('download_contract_version'));state=readiness(selected.get('download_readiness'),'resolver')
        url,rtype=_resolver_target(selected)
        if not url:continue
        host=str(selected.get('host') or urllib.parse.urlsplit(url).hostname or '').casefold().removeprefix('www.')
        if rtype in _TYPE_LABELS:label=_TYPE_LABELS[rtype]
        else:
            from .gamesourcehub_transport import _host_service
            label=_host_service(host or url) or 'GameSourceHub'
        identity=str(selected.get('uri_id') or selected.get('resolver_id') or url)
        token=hashlib.sha1(identity.encode('utf-8','ignore')).hexdigest()[:10]
        variant=f'resolver-{token}';item=dict(base)
        detail=str(selected.get('label') or '').strip()[:64]
        suffix=f' · {detail}' if detail and detail.casefold() not in {label.casefold(),'download','download here'} else ''
        resolver_owner='GameDeck' if can_resolve_known_hoster(url) else 'GameSourceHub'
        item.update({'id':f'{base_id}::method:{variant}','base_id':base_id,'variant_id':variant,
            'method_label':tr(f'Direct · {label}{suffix} · résolu au clic par {resolver_owner}', f'Direct · {label}{suffix} · resolved on click by {resolver_owner}'),'method_uri_count':1,'method_file_count':1,
            'kind':'resolver','transport':'gamesourcehub-resolver','url':url,'filename':str(selected.get('filename') or '')[:255],
            'download_uris':[selected],'method_hosts':[label],'resolver':rtype,'resolver_id':str(selected.get('resolver_id') or '')[:128],
            'uri_id':str(selected.get('uri_id') or '')[:128],'executable':False,'download_readiness':state,'download_route_reason':route_reason(state,resolver_owner)})
        if selected.get('checksum'):item['checksum']=selected.get('checksum')
        apply_package(item,selected)
        out.append(item)
    return out


def _cookie_header(cookies,url):
    if isinstance(cookies,list):return scoped_cookies(cookies,url)
    host=(urllib.parse.urlsplit(url).hostname or '').casefold();pairs=[]
    if isinstance(cookies,dict):cookies=[{'name':k,'value':v} for k,v in cookies.items()]
    if isinstance(cookies,str):
        raw=cookies.strip()
        return raw[:8192] if raw and '\r' not in raw and '\n' not in raw else ''
    for row in cookies or []:
        if not isinstance(row,dict):continue
        name=str(row.get('name') or '').strip();value=str(row.get('value') or '')
        domain=str(row.get('domain') or '').strip().casefold().lstrip('.')
        if not name or any(ch in name+value for ch in '\r\n'):continue
        if domain and not (host==domain or host.endswith('.'+domain)):continue
        pairs.append(f'{name}={value}')
    return '; '.join(pairs)[:8192]


def _request_headers(*rows,url='',cookies=None):
    out={}
    for row in rows:
        if not isinstance(row,dict):continue
        for key,value in row.items():
            name=str(key or '').strip();val=str(value or '').strip()
            if name.casefold() in _ALLOWED_HEADERS and val and not any(ord(c)<32 or ord(c)==127 for c in val):out[name]=val[:8192]
    cookie=_cookie_header(cookies,url)
    if cookie and not any(str(k).casefold()=='cookie' for k in out):out['Cookie']=cookie
    return out


def _target_part(target,doc,selected):
    request,aria,top_request,aria_headers,end=target_context(target,doc)
    url=_https_url(target.get('final_url') or target.get('url') or request.get('url') or aria.get('url') or doc.get('final_url') or top_request.get('url'))
    if not url:return None
    headers=_request_headers(doc.get('headers'),top_request.get('headers'),aria_headers,target.get('headers'),request.get('headers'),url=url,
        cookies=request.get('cookies',target.get('cookies',top_request.get('cookies',doc.get('cookies')))))
    if request.get('cookie_header') and not any(k.lower()=='cookie' for k in headers):headers.update(_request_headers({'Cookie':request['cookie_header']}))
    filename=str(target.get('filename') or request.get('filename') or aria.get('out') or doc.get('filename') or top_request.get('filename') or Path(urllib.parse.urlsplit(url).path).name or 'download.bin')[:255]
    part={'url':url,'filename':filename,'checksum':target.get('checksum') or selected.get('checksum'),'_aria2c_ready':True}
    if headers:part['_headers']=headers
    if end:part['_expires_at']=end
    size=target.get('content_length')
    if isinstance(size,int) and not isinstance(size,bool) and size>0:part['content_length']=size
    return part


def _ready_targets(doc,selected):
    check_verdict(doc)
    groups=required_targets(doc,selected)
    if groups is not None:
        parts=[]
        for group in groups:
            options=[p for row in group if (p:=_target_part(row,doc,selected))]
            if not options:raise failure(doc,'incomplete_listing')
            first=options[0]
            mirrors=[p['url'] for p in options[1:] if p.get('_headers')==first.get('_headers') and p.get('_expires_at')==first.get('_expires_at') and p['url']!=first['url']]
            if mirrors:first['mirrors']=list(dict.fromkeys(mirrors))
            parts.append(first)
        if len({p['filename'].casefold() for p in parts})!=len(parts):raise failure(doc,'incomplete_listing')
        return parts
    rows=[x for x in (doc.get('targets') or []) if isinstance(x,dict)]
    has_targets=bool(rows)
    if not rows:rows=[doc]
    strict=str(doc.get('schema') or '')==GSH_RESOLUTION_SCHEMA
    top_ready=doc.get('aria2c_ready') is True
    parts=[]
    for row in rows:
        # With a targets[] list each target carries its own verdict; the top-level
        # aria2c_ready only describes the *primary* target. An earlier version applied it to every
        # target, so a hoster landing page listed next to the real file became a second
        # "volume" and the install downloaded HTML.
        row_ready=target_ready(row) or (top_ready and not has_targets)
        if strict and not row_ready:continue
        part=_target_part(row,doc,selected)
        if part:parts.append(part)
    # Same filename = the same payload from another mirror. Mirrors share the primary's
    # request context only when their headers match; otherwise the extra copy is dropped.
    grouped=[]
    for part in parts:
        hit=next((x for x in grouped if x['filename'].casefold()==part['filename'].casefold()),None)
        if hit:
            if part.get('_headers')==hit.get('_headers') and part.get('_expires_at')==hit.get('_expires_at') and part['url']!=hit['url'] and part['url'] not in hit.setdefault('mirrors',[]):hit['mirrors'].append(part['url'])
            if not hit.get('mirrors'):hit.pop('mirrors',None)
        else:grouped.append(part)
    if len(grouped)>1:
        # Several different files are a multi-volume set only when they look like one
        # (Game.part1.rar/.part2.rar, .7z.001…). Otherwise GameSourceHub returned
        # alternatives: keep its first (preferred) ready target.
        from .gamesourcehub_multipart import _multipart_descriptor
        descs=[_multipart_descriptor(x['filename']) for x in grouped]
        if all(descs) and len({(d[0],d[1]) for d in descs})==1:
            grouped=[x for _,x in sorted(zip([d[2] for d in descs],grouped),key=lambda t:t[0])]
        else:
            grouped=grouped[:1]
    return grouped


def _minimal_payload(item,selected,url='',rtype=''):
    payload={'url':str(url or selected.get('url') or item.get('url') or '')}
    if rtype=='aria2':payload['mode']='aria2'  # GameSourceHub's bare payload probe
    return payload


def _full_payload(item,selected,url='',rtype=''):
    payload=_minimal_payload(item,selected,url,rtype)
    payload.update({'source':str(item.get('origin_source') or '').strip().casefold(),'resolver':rtype or str(selected.get('resolver') or item.get('resolver') or ''),
        'resolver_id':str(selected.get('resolver_id') or item.get('resolver_id') or ''),'uri_id':str(selected.get('uri_id') or item.get('uri_id') or ''),
        'page_url':str(item.get('page_url') or ''),'title':str(item.get('title') or '')[:256]})
    if _https_url(item.get('page_url')):payload['referrer']=str(item.get('page_url'))
    for key in ('release_id','canonical_game_id','package_type','install_mode','target_version','requires_version','platform','region'):
        value=selected.get(key) if selected.get(key) not in (None,'') else item.get(key)
        if isinstance(value,str) and value:payload[key]=value[:256]
    if isinstance(item.get('requires_existing_game'),bool):payload['requires_existing_game']=item['requires_existing_game']
    return {k:v for k,v in payload.items() if v not in ('',None)}


def _advertised_resolvers(caps):
    """GameSourceHub lists resolvers as objects ``{"id": "pearcrypt", ...}``.

    an earlier version stringified the objects, so the advertised set never contained ``pearcrypt``
    and *every* runtime resolution against a real GameSourceHub failed with
    "resolver non annoncé". Plain string lists (tests/older mirrors) stay accepted.
    """
    out=set()
    for value in caps.get('resolvers') or []:
        if isinstance(value,dict):value=value.get('id') or value.get('name') or ''
        value=str(value or '').strip().casefold()
        if value:out.add(value)
    return out


_REASON_TEXT={
    'password_protected':tr('fichier protégé par mot de passe', 'password-protected file'),
    'download_not_allowed':tr('téléchargement refusé par l’hébergeur pour ce fichier', 'download refused by the host for this file'),
}


def _retry_after(doc):
    return delay(doc)


def _not_ready_error(doc,rtype):
    state=readiness(doc.get('download_readiness'))
    status=str(doc.get('status') or tr('non prêt', 'not ready'))[:64]
    if not state and readiness(status):state=readiness(status)
    label=_TYPE_LABELS.get(rtype) or (tr('hébergeur', 'host') if rtype=='hoster' else tr('lien', 'link'))
    reason=_REASON_TEXT.get(str(doc.get('reason') or '').casefold())
    wait=_retry_after(doc)
    # GameSourceHub >= 0.1.156 says *why* (password, refusal, hoster paused after
    # repeated errors). A generic "captcha / formulaire" message sent users hunting for
    # the wrong problem.
    if reason:
        return GameSourceHubLinkError(tr(f'{label} : {reason}. Choisir une autre méthode ou un torrent.', f'{label}: {reason}. Choose another method or a torrent.'))
    if wait:
        return GameSourceHubLinkError(tr(f'{label} : GameSourceHub a mis cet hébergeur en pause après plusieurs erreurs — réessayer dans ~{wait} s ou choisir une autre méthode.', f'{label}: GameSourceHub paused this host after several errors — try again in ~{wait} s or choose another method.'))
    try:http_status=int(doc.get('http_status') or 0)
    except (TypeError,ValueError):http_status=0
    if state!='ready' and http_status in {404,410}:state='broken'
    if state=='interactive' or doc.get('challenge') is True:
        return GameSourceHubLinkError(tr(f'{label} : protection anti-bot, captcha ou connexion requise — ce lien ne peut pas être téléchargé automatiquement ({status}). Choisir une autre méthode ou un torrent.', f'{label}: anti-bot protection, captcha or login required — this link cannot be downloaded automatically ({status}). Choose another method or a torrent.'))
    if state=='broken':
        return GameSourceHubLinkError(tr(f'{label} : lien mort ou fichier supprimé chez l’hébergeur ({status}). Choisir une autre méthode.', f'{label}: dead link or file deleted at the host ({status}). Choose another method.'))
    if rtype in {'hoster','aria2'}:
        return GameSourceHubLinkError(tr(f'Hébergeur : aucun fichier prêt à télécharger n’est disponible ({status}) — ce site exige probablement un formulaire, un délai ou un captcha. Choisir une autre méthode ou un torrent.', f'Host: no file ready to download is available ({status}) — this site probably requires a form, a wait or a captcha. Choose another method or a torrent.'))
    return GameSourceHubLinkError(tr(f'GameSourceHub a résolu le conteneur mais aucun fichier prêt à télécharger n’est disponible ({status}). Réessayer plus tard ou choisir une autre méthode.', f'GameSourceHub resolved the container but no file ready to download is available ({status}). Try again later or choose another method.'))


def _http_error_message(exc):
    code=int(getattr(exc,'code',0) or 0)
    if code in {429,503}:
        wait=retry_seconds(exc.headers.get('Retry-After')) if exc.headers else 0
        return failure({'retry_after':wait,'retryable':True},'rate_limited' if code==429 else 'upstream_timeout')
    if code in {401,403}:return GameSourceHubLinkError(tr(f'GameSourceHub refuse l’accès au resolver (HTTP {code}) : vérifier l’accès configuré à cette API.', f'GameSourceHub refuses access to the resolver (HTTP {code}): check the access set up for this API.'), 'authentication_required' if code==401 else 'access_denied', False, authoritative=True)
    if code==409:return GameSourceHubLinkError(tr('La sélection a changé côté GameSourceHub (HTTP 409) ; actualiser les versions.', 'The selection changed on the GameSourceHub side (HTTP 409); refresh the versions.'), 'selection_conflict', False, authoritative=True)
    return None


class GameSourceHubResolverMixin:
    def _gsh_resolver_endpoints(self,item=None,selected=None):
        """Resolver endpoints, most trusted first: the user's ``resolver_url``, the
        catalogue's advertisement, then the catalogue's own origin.

        an earlier version put each release's ``runtime_resolver_endpoint`` first and joined it
        to the *document* URL. GameSourceHub publishes it relative (``/api/download-
        resolver/resolve``) precisely because it belongs to the advertised instance: on
        a Gitea-hosted catalogue every click first probed Gitea (404), and an absolute
        per-release value could have overridden the user's own resolver. Per-release
        endpoints are therefore never used as a server address.
        """
        meta=getattr(self,'_meta',{}) or {}
        out=[]
        for value in (getattr(self,'resolver_url',''),getattr(self,'_gsh_unit_resolver_url',''),meta.get('runtime_resolver_url'),meta.get('resolver_url'),getattr(self,'url','')):
            endpoint=_resolve_endpoint(value)
            if endpoint and endpoint not in out:out.append(endpoint)
        return out

    def _gsh_resolver_policy(self):
        meta=getattr(self,'_meta',{}) or {}
        # An explicit per-source resolver_url is the user's choice: keep local-first.
        if getattr(self,'resolver_url',''):return 'fallback'
        policy=str(meta.get('resolver_policy') or 'fallback').casefold()
        return policy if policy in RESOLVER_POLICIES else 'fallback'

    def _gsh_capability_snapshot(self,endpoint):
        now=time.monotonic();cache=getattr(self,'_gsh_capabilities_cache',None)
        if not isinstance(cache,dict):cache={};self._gsh_capabilities_cache=cache
        hit=cache.get(endpoint)
        if hit and now-hit[0]<60:return hit[1],hit[2]
        caps,_=resolver_fetch(fetch_json_request,_capabilities_endpoint(endpoint),provider=self,headers=GSH_CLIENT_HEADERS,timeout=8,max_bytes=256*1024)
        if not isinstance(caps,dict):raise RuntimeError(tr('capabilities invalides', 'invalid capabilities'))
        snapshot=(_advertised_resolvers(caps),contract_version(caps))
        if len(cache)>=8:cache.clear()
        cache[endpoint]=(now,*snapshot)
        return snapshot

    @observed('gsh.runtime_resolve',memory=True)
    @operation
    def resolve_download(self,item):
        if not isinstance(item,dict) or str(item.get('kind') or '').casefold() not in _RESOLVER_KINDS:return item
        if item.get('resolver_parts'):
            from ..core.account_links import without_account_uris;item=without_account_uris(item)   # Never a host that needs the source's account
            if item is None:raise RuntimeError(tr('Ce fichier n’est téléchargeable qu’avec un compte sur le site de la source : choisir une autre méthode.', 'This file can only be downloaded with an account on the source’s site: choose another method.'))
            from .gamesourcehub_runtime_multipart import resolve_multipart
            return self._gsh_refreshable(item,resolve_multipart(self,item))
        selected=next((x for x in item.get('download_uris') or [] if isinstance(x,dict) and str(x.get('kind') or '').casefold() in _RESOLVER_KINDS),{})
        if not selected and item.get('url'):selected={'url':item.get('url'),'resolver':item.get('resolver')}
        selected=as_runtime_uri(selected,item.get('download_contract_version'));catalog_state=readiness(selected.get('download_readiness'))
        url,rtype=_resolver_target(selected,item.get('url'))
        if not url and not any(isinstance(x,dict) and str(x.get('kind') or '').casefold() in _RESOLVER_KINDS for x in item.get('download_uris') or []):
            # A plain link — not one the hub lists as needing a resolver it does not name — that is a page GameDeck passes
            # by itself (measured: FileDitch links listed as archives « runtime »): its own flow, as for a link listed ready.
            local,refusal=_local_hoster_attempt(item,_https_url(selected.get('url') or item.get('url') or ''))
            if local is not None:return local
            if refusal:raise RuntimeError(str(refusal))  # The hoster's own refusal says more than « no resolver ».
        if not url:
            raise RuntimeError(tr('Resolver GameSourceHub refusé : seul un conteneur PearCrypt/FileCrypt, un shortlink Zovo, une action AnkerGames/Appnetica ou un lien hébergeur annoncé par GameSourceHub est accepté', 'GameSourceHub resolver refused: only a PearCrypt/FileCrypt container, a Zovo shortlink, an AnkerGames/Appnetica action or a host link announced by GameSourceHub is accepted'))
        if catalog_state in {'interactive','broken'}:raise _not_ready_error({'download_readiness':catalog_state,'status':'catalogue'},rtype)
        # Deterministic public hosters are resolved on-device first so short-lived
        # signed links never need to live in catalog.json. GameSourceHub remains the
        # fallback for browser/challenge flows and for local resolver drift.
        policy=self._gsh_resolver_policy()
        local,local_error=(None,'') if policy!='fallback' else _local_hoster_attempt(item,url)
        if local is not None:return local
        errors=[]
        for endpoint in self._gsh_resolver_endpoints(item,selected):
            try:
                # Probe prevents accidentally POSTing resolver payloads to a Gitea/GitHub
                # origin when catalog.json is only a published mirror.
                advertised,caps_version=self._gsh_capability_snapshot(endpoint)
                if rtype=='appnetica' and rtype not in advertised:
                    raise GameSourceHubLinkError(tr('GameSourceHub : resolver non annoncé « appnetica » — mettre GameSourceHub à jour (0.1.240+).', 'GameSourceHub: resolver “appnetica” not announced — update GameSourceHub (0.1.240+).'))
                if (rtype=='zovo' and rtype not in advertised) or (advertised and rtype not in advertised):
                    raise GameSourceHubLinkError(tr(f'GameSourceHub : resolver non annoncé « {rtype} » — mettre GameSourceHub à jour (0.1.178+ pour Zovo, 0.1.155+ pour AnkerGames).', f'GameSourceHub: resolver “{rtype}” not announced — update GameSourceHub (0.1.178+ for Zovo, 0.1.155+ for AnkerGames).'))
                try:doc,_=resolver_fetch(fetch_json_request,endpoint,provider=self,method='POST',payload=_full_payload(item,selected,url,rtype),headers=GSH_CLIENT_HEADERS,timeout=RESOLVE_TIMEOUT_SECONDS,max_bytes=2*1024*1024)
                except urllib.error.HTTPError as exc:
                    mapped=_http_error_message(exc)
                    if mapped is not None:exc.close();raise mapped
                    if exc.code not in {400,422}:raise
                    if caps_version>=2:raise GameSourceHubLinkError(tr('La variante choisie a été refusée par GameSourceHub ; actualiser la source.', 'The chosen variant was refused by GameSourceHub; refresh the source.'), 'selection_rejected', False, authoritative=True) from None
                    try:doc,_=resolver_fetch(fetch_json_request,endpoint,provider=self,method='POST',payload=_minimal_payload(item,selected,url,rtype),headers=GSH_CLIENT_HEADERS,timeout=RESOLVE_TIMEOUT_SECONDS,max_bytes=2*1024*1024)
                    except urllib.error.HTTPError as second:
                        mapped=_http_error_message(second)
                        if mapped is not None:second.close();raise mapped
                        raise GameSourceHubLinkError(tr(f'GameSourceHub ne sait pas résoudre ce lien (HTTP {second.code}).', f'GameSourceHub cannot resolve this link (HTTP {second.code}).')) from second
                if not isinstance(doc,dict):raise RuntimeError(tr('réponse resolver invalide', 'invalid resolver answer'))
                schema=str(doc.get('schema') or '');wire_version=contract_version(doc) or caps_version
                if schema and schema!=GSH_RESOLUTION_SCHEMA:raise RuntimeError(tr(f'contrat resolver non supporté: {schema}', f'unsupported resolver contract: {schema}'))
                public_browser_progress(doc)
                try:parts=_ready_targets(doc,{**item,**selected})
                except GameSourceHubLinkError as verdict:
                    # Local-first already tried this URI. remote_only remains literal.
                    # A delegated provider failure never makes its rejected target ready.
                    own=verdict.code=='interactive_required' and own_flow_after_interaction(doc,url)
                    if policy=='prefer_remote' and (own or (verdict.code=='client_resolution_required' and can_delegate(doc,url))):
                        local,local_error=_local_hoster_attempt(item,url)
                        if local is not None:return local
                    # The console's own flow for this hoster already said why (quota, file gone…): that is the answer to show.
                    if own and local_error:
                        raise GameSourceHubLinkError(local_error,'hoster_refused',False,authoritative=True) from None
                    raise
                if not parts:raise _not_ready_error(doc,rtype)
                out=dict(item);out.update({'kind':'http','transport':'http-multipart' if len(parts)>1 else 'http-resolved',
                    'url':parts[0]['url'],'filename':parts[0]['filename'],'parts':parts,'_trusted_hoster_resolution':True,
                    'resolver_status':str(doc.get('status') or 'ready')[:64],'resolver_schema':schema or GSH_RESOLUTION_SCHEMA,
                    'resolver_contract_version':wire_version,'download_readiness':'ready','download_route_reason':route_reason('ready',rtype),'resolver':rtype})
                if all(p.get('content_length') for p in parts):out['size_bytes']=sum(p['content_length'] for p in parts)
                return self._gsh_refreshable(item,out)
            except GameSourceHubLinkError as exc:
                if policy=='prefer_remote' and not exc.authoritative:
                    # GameSourceHub asked to be tried first, not to be the only path.
                    local,local_error=_local_hoster_attempt(item,url)
                    if local is not None:return local
                raise exc  # the API answered: another endpoint or a config hint would mislead
            except Exception as exc:errors.append(str(exc))
        if policy=='prefer_remote':
            local,local_error=_local_hoster_attempt(item,url)
            if local is not None:return local
        detail=' | '.join(errors[-2:]) if errors else tr('API resolver absente', 'resolver API missing')
        if local_error:
            # GameDeck already knows why the hoster failed (deleted file, password,
            # page changed…); "configure resolver_url" alone hid the actual cause.
            raise RuntimeError(tr(f'{local_error} — secours GameSourceHub injoignable ({detail}).', f'{local_error} — GameSourceHub fallback unreachable ({detail}).'))
        raise RuntimeError(tr('Résolution GameSourceHub impossible : API resolver injoignable. Configurer l’URL API GameSourceHub de cette source (QR JSON : resolver_url). ', 'GameSourceHub resolution failed: resolver API unreachable. Set the GameSourceHub API URL of this source (QR JSON: resolver_url). ')+detail)

    def _gsh_refreshable(self,source,resolved):
        if any(p.get('_expires_at') for p in resolved.get('parts') or []):
            from functools import partial
            resolved['_gsh_refresh']=partial(self.resolve_download,dict(source))
        return resolved


class HosterRefusal(str):
    """Why the console's own flow failed, with the delay and the file name when the hoster gave them."""
    retry_after=0;filename='';resume=None


def _local_hoster_attempt(item,url):
    """``(item, None)`` when GameDeck resolved the hoster itself, else ``(None, error)``."""
    from ..core.direct_hoster import HosterResolutionError, resolve_known_hoster_item
    if not can_resolve_known_hoster(url):return None,''
    from ..core.direct_hoster import deferred_item
    from ..core.direct_hoster_more import announced
    try:
        with announced():  # A wait the page imposes is not spent holding « Installer »: the transfer is created and waits.
            out=resolve_known_hoster_item({**dict(item),'kind':'http','transport':'http','url':url,'parts':[]})
    except HosterResolutionError as exc:
        refusal=HosterRefusal(str(exc)[:300]);refusal.retry_after=int(getattr(exc,'retry_after',0) or 0);refusal.filename=str(getattr(exc,'filename','') or '');refusal.resume=getattr(exc,'resume',None)
        waiting=deferred_item(item,url,refusal)  # A wait or a delay the hoster named with the file: the transfer waits for it and starts alone.
        return (waiting,'') if waiting is not None else (None,refusal)
    return (out,'') if out.get('_trusted_hoster_resolution') else (None,'')
