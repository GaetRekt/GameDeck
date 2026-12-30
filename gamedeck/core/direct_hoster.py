"""Resolve a small set of known file-hoster landing pages to real HTTPS files.

Remote manifests are untrusted, so this module only talks to hard-coded hoster/API
origins and only returns download URLs inside the same hoster's trusted storage zone.
Authentication material is runtime-only and must never be serialized into GameDeck
state or process arguments.
"""
from __future__ import annotations

import hashlib
import re
import time
import urllib.parse

from .secure_fetch import fetch_bytes, fetch_json_request
from .safety import safe_filename
from .direct_hoster_extra import can_resolve_extra_hoster, resolve_extra_hoster, wanting; from .i18n import tr

_GOFILE_UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 GameDeck/2.2'
_GOFILE_LANG = 'en-US'
# 2026 website token salt.  We still try to discover the live value from GoFile's own
# JS first so a salt rotation does not require a GameDeck release.
_GOFILE_SALT_FALLBACK = '12af056dacea0b'
_GOFILE_SALT_CACHE = {'value': '', 'at': 0.0}
_GOFILE_TOKEN_CACHE = {'value': '', 'at': 0.0}


class HosterResolutionError(RuntimeError):
    retry_after = 0  # Seconds the hoster itself asks to wait before another request (a free quota), when it says so.
    filename = ''    # The file name its page showed while refusing, when it did.


def _gofile_landing_id(url):
    try:p=urllib.parse.urlsplit(str(url or ''))
    except ValueError:return ''
    host=(p.hostname or '').casefold().removeprefix('www.')
    if host!='gofile.io':return ''
    m=re.fullmatch(r'/d/([A-Za-z0-9_-]{4,128})/?',p.path or '')
    return m.group(1) if m else ''


def _gofile_download_url(url):
    try:p=urllib.parse.urlsplit(str(url or ''))
    except ValueError:return False
    host=(p.hostname or '').casefold().removeprefix('www.')
    return (host=='gofile.io' or host.endswith('.gofile.io')) and p.scheme.casefold()=='https' and (p.path or '').startswith('/download/')


def _extract_gofile_salt(raw):
    text=raw.decode('utf-8','ignore') if isinstance(raw,(bytes,bytearray)) else str(raw or '')
    # Current script contains the literal salt in a token preimage.  Keep patterns
    # narrow: we never evaluate remote JavaScript.
    for pattern in (r'::([0-9a-f]{12,32})["\'`]', r'["\'`]([0-9a-f]{14})["\'`]'):
        hits=re.findall(pattern,text,re.I)
        if hits:
            # Prefer the last candidate: minified bundles often contain stale examples first.
            return str(hits[-1]).lower()
    return ''


def _gofile_salt():
    now=time.time()
    if _GOFILE_SALT_CACHE['value'] and now-float(_GOFILE_SALT_CACHE['at'] or 0)<6*3600:
        return _GOFILE_SALT_CACHE['value']
    salt=''
    for script in ('https://gofile.io/js/wt.obf.js','https://gofile.io/dist/js/wt.obf.js','https://gofile.io/dist/js/alljs.js'):
        try:
            raw,_=fetch_bytes(script,headers={'User-Agent':_GOFILE_UA,'Accept':'application/javascript,text/javascript,*/*'},timeout=8,max_bytes=768*1024)
            salt=_extract_gofile_salt(raw)
            if salt:break
        except Exception:
            continue
    salt=salt or _GOFILE_SALT_FALLBACK
    _GOFILE_SALT_CACHE.update(value=salt,at=now)
    return salt


def _gofile_website_token(account_token=''):
    slot=int(time.time())//14400
    raw=f'{_GOFILE_UA}::{_GOFILE_LANG}::{account_token}::{slot}::{_gofile_salt()}'
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def _gofile_headers(account_token=''):
    headers={'User-Agent':_GOFILE_UA,'X-BL':_GOFILE_LANG,'X-Website-Token':_gofile_website_token(account_token)}
    if account_token:headers['Authorization']=f'Bearer {account_token}'
    return headers


def _gofile_guest_token(force=False):
    now=time.time();cached=str(_GOFILE_TOKEN_CACHE.get('value') or '')
    if not force and cached and now-float(_GOFILE_TOKEN_CACHE.get('at') or 0)<12*3600:return cached
    try:
        doc,_=fetch_json_request('https://api.gofile.io/accounts',method='POST',raw=b'',headers=_gofile_headers(''),timeout=12,max_bytes=256*1024)
    except Exception as exc:
        raise HosterResolutionError(tr(f'GoFile : création de session temporaire impossible ({exc})', f'GoFile: temporary session cannot be created ({exc})')) from exc
    token=str(((doc or {}).get('data') or {}).get('token') or '').strip()
    if (doc or {}).get('status')!='ok' or not re.fullmatch(r'[A-Za-z0-9._~-]{16,256}',token):
        raise HosterResolutionError(tr('GoFile : session temporaire refusée', 'GoFile: temporary session refused'))
    _GOFILE_TOKEN_CACHE.update(value=token,at=now)
    return token


def _children(node):
    for key in ('children','childs','contents'):
        value=(node or {}).get(key)
        if isinstance(value,dict):return list(value.values())
        if isinstance(value,list):return value
    return []


def _flatten_gofile_files(node, token, out, prefix='', depth=0, seen=None):
    if depth>16 or len(out)>=256:return
    if seen is None:seen={str(x.get('filename') or '').casefold() for x in out if isinstance(x,dict)}
    if not isinstance(node,dict):return
    typ=str(node.get('type') or '').casefold()
    name=str(node.get('name') or '').strip()
    if typ=='file':
        url=str(node.get('link') or node.get('directLink') or '').strip()
        if not _gofile_download_url(url):return
        try:filename=safe_filename(name or urllib.parse.unquote(urllib.parse.urlsplit(url).path.rsplit('/',1)[-1]) or 'download.bin')
        except Exception:return
        # Share one set through the recursion instead of rebuilding it for every
        # file. Large GoFile folders therefore remain linear while renaming deterministically.
        if filename.casefold() in seen:
            stem,suffix=(filename.rsplit('.',1)+[''])[:2] if '.' in filename else (filename,'')
            n=2;candidate=filename
            while candidate.casefold() in seen and n<1000:
                candidate=f'{stem}-{n}'+(f'.{suffix}' if suffix else '');n+=1
            filename=candidate
        seen.add(filename.casefold())
        row={'url':url,'filename':filename,'_headers':{'Cookie':f'accountToken={token}','Authorization':f'Bearer {token}','Referer':'https://gofile.io/','User-Agent':_GOFILE_UA}}
        try:
            size=int(node.get('size') or node.get('size_bytes') or 0)
            if size>0:row['size_bytes']=size
        except (TypeError,ValueError):pass
        sha=str(node.get('sha256') or '').strip().lower()
        if re.fullmatch(r'[0-9a-f]{64}',sha):row['checksum']='sha256:'+sha
        out.append(row);return
    next_prefix=(prefix+'/'+name).strip('/') if name else prefix
    for child in _children(node):_flatten_gofile_files(child,token,out,next_prefix,depth+1,seen)


def _resolve_gofile(url):
    cid=_gofile_landing_id(url)
    if not cid:return None
    endpoint='https://api.gofile.io/contents/'+urllib.parse.quote(cid,safe='')+'?page=1&pageSize=1000&sortField=createTime&sortDirection=-1'
    doc=None;token=''
    for attempt in range(2):
        token=_gofile_guest_token(force=bool(attempt));headers=_gofile_headers(token)
        try:doc,_=fetch_json_request(endpoint,headers=headers,timeout=18,max_bytes=4*1024*1024)
        except Exception as exc:raise HosterResolutionError(tr(f'GoFile : impossible de lire le contenu partagé ({exc})', f'GoFile: shared content cannot be read ({exc})')) from exc
        status=str((doc or {}).get('status') or '')
        if status=='ok':break
        if attempt==0 and status.casefold() in {'error-wrongtoken','error-notauthenticated','error-badtoken'}:
            continue
        if 'password' in status.casefold():raise HosterResolutionError(tr('GoFile : ce partage est protégé par mot de passe', 'GoFile: this share is password-protected'))
        raise HosterResolutionError(tr(f'GoFile : partage indisponible ({status or "erreur inconnue"})', f'GoFile: share unavailable ({status or "erreur inconnue"})'))
    data=(doc or {}).get('data') or {};files=[];_flatten_gofile_files(data,token,files)
    if not files:raise HosterResolutionError(tr('GoFile : aucun fichier téléchargeable trouvé dans ce partage', 'GoFile: no downloadable file found in this share'))
    def priority(row):
        name=str(row.get('filename') or '').casefold()
        first=0 if re.search(r'\.part0*1\.rar$',name) or name.endswith(('.rar','.zip','.7z','.exe','.msi','.iso','.run','.sh')) else 1
        return (first,name)
    files.sort(key=priority)
    return files


def resolve_known_hoster_item(item):
    """Return a copy whose known landing-page URLs are expanded to direct file parts.

    Unknown URLs are returned untouched.  Runtime request headers are marked trusted
    and are intentionally dropped by persistent direct-state serialization.
    """
    out=dict(item or {})
    raw_parts=list(out.get('parts') or []) if isinstance(out.get('parts'),list) else []
    if not raw_parts:
        url=str(out.get('url') or out.get('uri') or '').strip()
        raw_parts=[{'url':url,'filename':out.get('filename') or ''}] if url else []
    expanded=[];changed=False;hosters=[]
    for raw in raw_parts:
        if not isinstance(raw,dict):continue
        url=str(raw.get('url') or '').strip();resolved=None;hoster=''
        if raw.get('_hoster_deferred'):expanded.append(dict(raw));continue  # The transfer itself will ask this page when the hoster allows it.
        if _gofile_landing_id(url):
            resolved=_resolve_gofile(url);hoster='GoFile'
        elif can_resolve_extra_hoster(url):
            try:
                with wanting(raw.get('filename'),out.get('version')):  # which file of a page that lists several (a Mail Cloud folder)
                    extra=resolve_extra_hoster(url,str(out.get('origin_source') or ''))
            except RuntimeError as exc:
                error=HosterResolutionError(str(exc));error.retry_after=int(getattr(exc,'retry_after',0) or 0);error.filename=str(getattr(exc,'filename','') or '');error.resume=getattr(exc,'resume',None)
                raise error from exc
            if extra:hoster,resolved=extra
        if resolved:
            for part in resolved:
                row=dict(part)
                if raw.get('checksum') and not row.get('checksum'):row['checksum']=raw.get('checksum')
                row.setdefault('_hoster_page',url)  # The public page the link came from: enough to ask for a new link after a restart.
                expanded.append(row)
            changed=True
            if hoster and hoster not in hosters:hosters.append(hoster)
        else:expanded.append(dict(raw))
    if not changed:return out
    if not expanded:raise HosterResolutionError(tr('Aucun fichier direct utilisable après résolution de l’hébergeur', 'No usable direct file after resolving the host'))
    out['kind']='http';out['transport']='http-hoster';out['parts']=expanded;out['url']=str(expanded[0].get('url') or '')
    out['filename']=str(expanded[0].get('filename') or out.get('filename') or 'download.bin')
    out['_trusted_hoster_resolution']=True
    out['hoster']=' + '.join(hosters) if hosters else 'Hoster'
    return out


def deferred_item(item, page, refusal):
    """The item as a transfer that will ask the hoster page itself once the delay the hoster announced is over.

    Only when the hoster named both the delay and the file: the transfer then waits, says until when, and starts alone."""
    name=str(getattr(refusal,'filename','') or '')
    if not int(getattr(refusal,'retry_after',0) or 0) or not name or not can_resolve_known_hoster(page):return None
    out={key:value for key,value in dict(item or {}).items() if key not in ('download_uris','resolver_parts','resolver','mirrors')}
    out.update({'kind':'http','transport':'http-resolved','url':page,'filename':name,'_trusted_hoster_resolution':True,
                'parts':[{'url':page,'filename':name,'_hoster_page':page,'_hoster_deferred':True}],'download_readiness':'ready'})
    if callable(getattr(refusal,'resume',None)):out['_hoster_resume']={page:refusal.resume}  # The visit already begun, for the transfer to go on with; memory only.
    return out


def can_resolve_known_hoster(url):
    return bool(_gofile_landing_id(url) or can_resolve_extra_hoster(url))


__all__=['HosterResolutionError','can_resolve_known_hoster','deferred_item','resolve_known_hoster_item']
