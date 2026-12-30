"""Hydra 4.3 ``uriGroups`` normalisation.

Hydra feeds in the wild use a few compatible shapes (named hoster groups, arrays of
URIs, or explicit part groups).  Keep the parser bounded and conservative, then project
all of them into GameDeck's existing package -> method -> part -> mirrors topology.
"""
from __future__ import annotations

import hashlib
import re
import urllib.parse

MAX_GROUPS=32
MAX_PARTS=128
MAX_MIRRORS=16
_FILE_EXT=re.compile(r'\.(?:torrent|zip|rar|7z|iso|exe|msi|run|sh|bin|img|pkg|tar|gz|xz|bz2|zst|001|002|003|004|005)(?:$|[?#])',re.I)
_PART_LABEL=re.compile(r'\b(?:part|volume|vol|file)\s*[-_.# ]*0*\d+\b',re.I)
_HOSTER_LANDING={
    'datanodes.to':'Datanodes','vikingfile.com':'VikingFile','vik1ngfile.site':'VikingFile',
    'filekeeper.net':'FileKeeper','swiftuploads.com':'SwiftUploads','up-4ever.net':'Up-4ever',
    'file-me.top':'File-me','file-me.com':'File-me','zovo.to':'Zovo',
}


def _safe_url(value):
    raw=str(value or '').strip()
    if raw.casefold().startswith('magnet:') and len(raw)<=8192:return raw
    if not raw.casefold().startswith('https://') or len(raw)>8192:return ''
    try:p=urllib.parse.urlsplit(raw)
    except ValueError:return ''
    return raw if p.hostname and p.username is None and p.password is None else ''


def _host(url):
    if str(url or '').casefold().startswith('magnet:'):return ''
    try:return (urllib.parse.urlsplit(str(url or '')).hostname or '').casefold().removeprefix('www.')
    except ValueError:return ''


def host_label(value):
    host=_host(value) or str(value or '').strip().casefold().removeprefix('www.')
    for token,label in _HOSTER_LANDING.items():
        if host==token or host.endswith('.'+token):return label
    if host.endswith('.archive.org') or host=='archive.org':return 'Archive.org'
    return host[:80] if '.' in host else str(value or '').strip()[:80]


def _archive_kind(url):
    try:p=urllib.parse.urlsplit(url)
    except ValueError:return ''
    host=(p.hostname or '').casefold().removeprefix('www.');path=p.path or ''
    if host=='archive.org':
        if path.startswith('/download/'):return 'direct'
        if path.startswith('/details/'):return 'landing'
    if host.endswith('.us.archive.org'):return 'direct'
    return ''


def url_kind(url,declared=''):
    raw=str(url or '');low=raw.casefold();decl=str(declared or '').casefold()
    if low.startswith('magnet:'):return 'torrent'
    if not low.startswith('https://'):return 'metadata'
    if low.split('?',1)[0].endswith('.torrent'):return 'torrent'
    archive=_archive_kind(raw)
    if archive:return archive
    if decl in {'metadata','landing','page','website','external'}:return 'landing'
    if decl in {'resolver','resolver-only','hoster'}:return 'resolver'
    host=_host(raw)
    # Known hoster domains are landing/runtime transports even when the share slug happens
    # to end in .rar/.zip. Their payload must be validated/resolved before aria2c sees it.
    if any(host==x or host.endswith('.'+x) for x in _HOSTER_LANDING):return 'resolver'
    # FuckingFast/PixelDrain/GoFile/MediaFire/Rootz share pages that GameDeck
    # resolves itself.  ``https://fuckingfast.co/<id>#Game.part01.rar`` used to match the
    # archive-extension rule below and its HTML page was downloaded as the volume.
    from ..core.direct_hoster import can_resolve_known_hoster
    if can_resolve_known_hoster(raw):return 'resolver'
    if _FILE_EXT.search(low.split('#',1)[0]):return 'direct'
    return 'direct'  # legacy Hydra compatibility for ordinary HTTPS artifacts


def _descriptor(raw,lookup=None):
    lookup=lookup or {}
    if isinstance(raw,str):raw={'url':raw}
    if not isinstance(raw,dict):return None
    url=_safe_url(raw.get('url') or raw.get('uri') or raw.get('href'))
    if not url:return None
    inherited=lookup.get(url,{}) if isinstance(lookup.get(url),dict) else {}
    out={'url':url}
    for key in ('filename','name','checksum','host','label','kind','download_readiness','resolver_type','runtime_resolver_type','resolver_id','uri_id'):
        value=raw.get(key) if raw.get(key) not in (None,'') else inherited.get(key)
        if value not in (None,''):
            out['filename' if key=='name' else key]=str(value).strip()[:256]
    kind=url_kind(url,out.get('kind'))
    if kind in {'direct','torrent','resolver'}:
        # Use the existing GameDeck/GSH transport vocabulary as well as an earlier version
        # classifier so downstream readiness/runtime code can consume the descriptor.
        out['kind']=kind
    if kind=='resolver' and not out.get('download_readiness'):
        out['download_readiness']='runtime'
        host=_host(url)
        if host=='zovo.to':out['resolver_type']='zovo'
        else:out.setdefault('resolver_type','hoster')
    if kind=='landing':out['hydra43_non_installable']=True
    out['hydra43_kind']=kind
    return out


def _raw_groups(item,extra=None):
    value=None
    for root in (item,extra if isinstance(extra,dict) else {}):
        if not isinstance(root,dict):continue
        value=root.get('uriGroups') if root.get('uriGroups') is not None else root.get('uri_groups')
        if value is not None:break
    if isinstance(value,dict):
        return [{'label':str(k),'uris':v if isinstance(v,list) else [v]} for k,v in list(value.items())[:MAX_GROUPS]]
    return list(value[:MAX_GROUPS]) if isinstance(value,list) else []


def _service_label(url,index):
    from .gamesourcehub_transport import _host_service
    try:label=_host_service(url)
    except Exception:label=''
    return str(label or host_label(url) or f'Miroir {index+1}')[:96]


def _group(raw,index,lookup):
    if isinstance(raw,list):
        uris=[x for x in (_descriptor(v,lookup) for v in raw[:MAX_PARTS]) if x]
        # Hydra 4.3 shape (string[][]): one hoster per group — name it after that hoster.
        return {'label':_service_label(uris[0]['url'],index) if uris else f'Miroir {index+1}','uris':uris}
    if isinstance(raw,str):return {'label':f'Miroir {index+1}','uris':[x for x in [_descriptor(raw,lookup)] if x]}
    if not isinstance(raw,dict):return None
    label=str(raw.get('name') or raw.get('label') or raw.get('host') or raw.get('downloader') or raw.get('provider') or f'Miroir {index+1}').strip()[:96]
    seq=None
    for key in ('uris','urls','files','parts','items','links'):
        value=raw.get(key)
        if isinstance(value,list):seq=value;break
    if seq is None:
        seq=[raw] if any(raw.get(k) for k in ('url','uri','href')) else []
    uris=[x for x in (_descriptor(v,lookup) for v in seq[:MAX_PARTS]) if x]
    if not uris:return None
    partish=any(raw.get(k) not in (None,'') for k in ('part','part_id','partIndex','part_index','filename','fileName')) or bool(_PART_LABEL.search(label))
    filename=str(raw.get('filename') or raw.get('fileName') or '').strip()[:255]
    checksum=str(raw.get('checksum') or '').strip()[:160]
    return {'label':label,'uris':uris,'partish':partish,'filename':filename,'checksum':checksum}


def _lookup(item):
    out={}
    for raw in item.get('uris') or [] if isinstance(item,dict) else []:
        d=_descriptor(raw,{})
        if d:out[d['url']]=d
    return out


_REAL_NAME=re.compile(r'\.[A-Za-z0-9]{1,8}$')


def _hash_filename(url):
    """Hydra 4.3 ``getFilenameHintFromHash``: ``…/abc#Game.part01.rar`` names the file."""
    raw=str(url or '')
    if raw.casefold().startswith('magnet:') or '#' not in raw:return ''
    frag=raw.split('#',1)[1]
    if not frag or frag.casefold().startswith('http') or '.' not in frag or '=' in frag:return ''
    name=urllib.parse.unquote(frag).replace('\\','/').rsplit('/',1)[-1].strip()
    return name[:255] if name not in {'.','..'} and not any(ord(c)<32 for c in name) else ''


def _filename(desc,index):
    name=str(desc.get('filename') or '').strip()
    if name:return name[:255]
    name=_hash_filename(desc.get('url'))
    if name:return name
    try:name=urllib.parse.unquote(urllib.parse.urlsplit(desc.get('url','')).path.rsplit('/',1)[-1])
    except Exception:name=''
    return (name or f'part-{index+1:03d}.bin')[:255]


def _same_volume(a,b,ai,bi):
    """Two hosters' parts are mirrors only when both carry the same real file name."""
    na=_filename(a,ai).casefold();nb=_filename(b,bi).casefold()
    return bool(_REAL_NAME.search(na) and na==nb)


def _part_mode(groups):
    if not groups:return []
    parts=[]
    for index,g in enumerate(groups[:MAX_PARTS]):
        mirrors=[x for x in g['uris'][:MAX_MIRRORS] if x.get('hydra43_kind') not in {'landing','metadata'}]
        if not mirrors:return []
        parts.append({'part_id':str(index+1),'required':True,'filename':g.get('filename') or _filename(mirrors[0],index),'checksum':g.get('checksum') or mirrors[0].get('checksum') or '','mirrors':mirrors})
    hosts=[]
    for p in parts:
        for d in p['mirrors']:
            h=_host(d['url'])
            if h and h not in hosts:hosts.append(h)
    complete=[h for h in hosts if all(any(_host(d['url'])==h for d in p['mirrors']) for p in parts)]
    methods=[]
    for h in complete or [None]:
        ordered=[]
        for p in parts:
            mirrors=sorted(p['mirrors'],key=lambda d:0 if h and _host(d['url'])==h else 1)
            ordered.append({**p,'mirrors':mirrors})
        methods.append({'method_id':'hydra43-'+(h or 'mixed'),'kind':'direct','label':host_label(h) if h else 'Hydra 4.3','parts':ordered,'hydra43':True,'hydra43_complete':True,'hydra43_host_method':True})
    return methods


def _hoster_mode(groups):
    # Torrent is a complete alternative even when it is one URI next to a 50-volume
    # direct method. Completeness for direct/hoster groups is compared only with the
    # other direct/hoster groups, never with the torrent lane.
    usable_by_group=[]
    for g in groups:
        usable=[x for x in g['uris'] if x.get('hydra43_kind') not in {'landing','metadata'}]
        usable_by_group.append(usable)
    direct_lengths=[len(u) for u in usable_by_group if u and not all(x.get('hydra43_kind')=='torrent' for x in u)]
    max_direct_parts=max(direct_lengths,default=0);methods=[]
    for gi,(g,usable) in enumerate(zip(groups,usable_by_group)):
        torrent_only=bool(usable) and all(x.get('hydra43_kind')=='torrent' for x in usable)
        # A Hydra 4.3 group lists *all* the parts of one hoster, so every group
        # of 2+ parts is complete by contract — two hosters may split differently.
        # Only a lone URI next to multi-part groups is a truncated set.
        complete=bool(usable) and (torrent_only or len(usable)>=2 or max_direct_parts<=1)
        if not complete:continue
        parts=[]
        for pi,primary in enumerate(usable[:MAX_PARTS]):
            mirrors=[primary]
            # Another hoster serves the same volume only if it has the same part count
            # *and* the same file name at that position (never guess by index alone).
            for other in groups:
                if other is g or len(other['uris'])!=len(g['uris']) or pi>=len(other['uris']):continue
                alt=other['uris'][pi]
                if not _same_volume(primary,alt,pi,pi):continue
                if alt.get('hydra43_kind') not in {'landing','metadata'} and alt['url'] not in {x['url'] for x in mirrors}:mirrors.append(alt)
            checksum=str(primary.get('checksum') or '').strip()
            if checksum:mirrors=[x for x in mirrors if not x.get('checksum') or str(x.get('checksum')).casefold()==checksum.casefold()]
            parts.append({'part_id':str(pi+1),'required':True,'filename':_filename(primary,pi),'checksum':checksum,'mirrors':mirrors[:MAX_MIRRORS]})
        if not parts:continue
        kinds={x.get('hydra43_kind') for p in parts for x in p['mirrors']}
        method_kind='torrent' if kinds=={'torrent'} else 'direct'
        label=g.get('label') or host_label(parts[0]['mirrors'][0]['url']) or f'Miroir {gi+1}'
        methods.append({'method_id':f'hydra43-{gi+1}-{hashlib.sha1(label.encode("utf-8","ignore")).hexdigest()[:6]}','kind':method_kind,'label':label,'parts':parts,'hydra43':True,'hydra43_complete':True,'hydra43_host_method':True})
    return methods


def canonical_uri_group_methods(item,extra=None):
    lookup=_lookup(item if isinstance(item,dict) else {})
    groups=[]
    for i,raw in enumerate(_raw_groups(item,extra)):
        g=_group(raw,i,lookup)
        if g:groups.append(g)
    if not groups:return []
    if all(g.get('partish') for g in groups):return _part_mode(groups)
    return _hoster_mode(groups)


def canonical_uri_group_packages(item,extra=None):
    methods=canonical_uri_group_methods(item,extra)
    if not methods:return []
    return [{'package_id':'hydra43','package_type':'full_game','methods':methods}]


def uri_group_summary(item,extra=None):
    groups=_raw_groups(item,extra)
    methods=canonical_uri_group_methods(item,extra)
    if not groups:return {}
    return {'schema':'hydra-4.3-uri-groups','group_count':len(groups),'complete_method_count':len(methods),'methods':['torrent' if m.get('kind')=='torrent' else 'direct' for m in methods]}

__all__=['canonical_uri_group_methods','canonical_uri_group_packages','host_label','uri_group_summary','url_kind']
