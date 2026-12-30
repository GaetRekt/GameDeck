"""GameSourceHub transport contracts understood by GameDeck.

0.1.174 adds ``gamesourcehub-download-options-v1``: a sparse topology describing
package -> method -> required part -> mirrors. It references the stable ``uri_ids``
already present in legacy ``uris[]`` instead of duplicating URLs. GameDeck resolves
those references into its existing torrent/direct-multipart lanes and keeps ``uris[]``
as a compatibility/JIT-resolver fallback.
"""
from __future__ import annotations
from .gsh_plan_identity import known_part_size; from .gsh_link_access import public_access
import hashlib
from .gsh_download_selection import display_metadata, selection_blocked
import urllib.parse
from .hydra_uri_groups import canonical_uri_group_packages

GSH_URI_TEXT_KEYS = (
    'resolver', 'resolver_id', 'uri_id', 'package_type', 'install_mode', 'target_version',
    'requires_version', 'package_confidence', 'classification_reason',
    'resolver_type', 'resolver_endpoint', 'runtime_resolver_type', 'runtime_resolver_endpoint',
    'runtime_resolver_id', 'runtime_resolver_status', 'runtime_resolver_reason', 'contract_version',
    'download_readiness', 'resolution_reason',
)
PACKAGE_TEXT_KEYS=('package_type','install_mode','target_version','requires_version','package_confidence','classification_reason')
_REF_KEYS=('uri_ids','mirror_uri_ids','mirrors','uris','alternatives')


def _text(value,limit=512):return str(value or '').strip()[:limit]
def _rows(value):return list(value) if isinstance(value,list) else []
def _dict(value):return dict(value) if isinstance(value,dict) else {}


def _safe_url(value):
    raw=_text(value,8192);low=raw.casefold()
    if low.startswith('magnet:'):return raw
    if not low.startswith('https://'):return ''
    try:p=urllib.parse.urlsplit(raw)
    except ValueError:return ''
    return raw if p.hostname and p.username is None and p.password is None else ''


def _descriptor(raw,inherited=None):
    if isinstance(raw,str):raw={'url':raw}
    if not isinstance(raw,dict):return None
    inherited=_dict(inherited);url=_safe_url(raw.get('url') or raw.get('uri') or raw.get('href'))
    if not url:return None
    out={'url':url};out.update(display_metadata(raw))
    if (access:=public_access(raw,url,inherited)):out['link_access']=access  # The source's public container password, for this link only.
    for key in ('kind','label','host','filename','name','checksum','download_readiness','resolver_type','resolver_endpoint','runtime_resolver_type','runtime_resolver_endpoint','resolver_id','uri_id'):
        value=raw.get(key) if raw.get(key) not in (None,'') else inherited.get(key)
        if value not in (None,''):out['filename' if key=='name' and 'filename' not in out else key]=_text(value,8192 if key.endswith('endpoint') else 256)
    for key in PACKAGE_TEXT_KEYS:
        value=raw.get(key) if raw.get(key) not in (None,'') else inherited.get(key)
        if value not in (None,''):out[key]=_text(value,256)
    for key in ('requires_existing_game','aria2c_ready'):
        value=raw.get(key) if isinstance(raw.get(key),bool) else inherited.get(key)
        if isinstance(value,bool):out[key]=value
    try:
        if raw.get('size_bytes') is not None:out['size_bytes']=max(0,int(raw.get('size_bytes') or 0))
    except (TypeError,ValueError):pass
    return out


def _uri_lookup(item):
    lookup={};ids=_rows(item.get('uri_ids'));uris=_rows(item.get('uris'))
    for index,raw in enumerate(uris):
        if not isinstance(raw,(dict,str)):continue
        row=_descriptor(raw)
        if not row:continue
        keys=[]
        if isinstance(raw,dict):keys += [raw.get('uri_id'),raw.get('id')]
        if index<len(ids):keys.append(ids[index])
        for key in keys:
            key=_text(key,256)
            if key:lookup[key]=row
    return lookup


def _resolve_ref(raw,lookup,inherited=None):
    if isinstance(raw,str):
        hit=lookup.get(raw.strip())
        return _descriptor(hit,inherited) if hit else _descriptor(raw,inherited)
    if not isinstance(raw,dict):return None
    ref=_text(raw.get('uri_id') or raw.get('ref') or raw.get('uri_ref') or raw.get('id'),256)
    if ref and ref in lookup:
        base=dict(lookup[ref]);overlay={k:v for k,v in raw.items() if k not in {'url','uri','href'}}
        return _descriptor({**base,**overlay},inherited)
    return _descriptor(raw,inherited)


def _refs(container,lookup,inherited=None):
    out=[]
    if not isinstance(container,dict):return out
    for key in _REF_KEYS:
        value=container.get(key)
        seq=value if isinstance(value,list) else ([value] if isinstance(value,(str,dict)) else [])
        for raw in seq:
            row=_resolve_ref(raw,lookup,inherited)
            if row and row['url'] not in {x['url'] for x in out}:out.append(row)
    own=_resolve_ref(container,lookup,inherited)
    if own and own['url'] not in {x['url'] for x in out}:out.insert(0,own)
    return out[:64]


def _options_block(item,extra=None):
    for root in (item,extra if isinstance(extra,dict) else {}):
        block=root.get('download_options') if isinstance(root,dict) else None
        if isinstance(block,dict) and (block.get('schema')=='gamesourcehub-download-options-v1' or isinstance(block.get('options'),list)):
            return block
        if isinstance(block,list):return {'schema':'gamesourcehub-download-options-v1','options':block}
    return {}


def _legacy_package_rows(item,extra=None):
    for root in (item,extra if isinstance(extra,dict) else {}):
        if not isinstance(root,dict):continue
        for key in ('download_packages','packages'):
            if _rows(root.get(key)):return _rows(root.get(key))
        for key in ('download_contract','downloads','download'):
            block=_dict(root.get(key))
            if _rows(block.get('packages')):return _rows(block.get('packages'))
    return []


def _part_rows(container):
    if not isinstance(container,dict):return []
    for key in ('parts','required_parts','files','volumes','groups'):
        if _rows(container.get(key)):return _rows(container.get(key))
    multipart=_dict(container.get('multipart'))
    for key in ('parts','required_parts','files','volumes','groups'):
        if _rows(multipart.get(key)):return _rows(multipart.get(key))
    return []


def _normal_method(raw,lookup,inherited,option_id=''):
    method=_dict(raw.get('method')) if isinstance(raw.get('method'),dict) else ({'kind':raw.get('method'),'method_id':raw.get('method')} if isinstance(raw.get('method'),str) else raw)
    result={'method_id':_text(method.get('method_id') or method.get('id') or method.get('key') or option_id or 'method',128)}
    for key in ('kind','transport','type','label','download_readiness','resolver_type','resolver_endpoint','runtime_resolver_type','runtime_resolver_endpoint'):
        if method.get(key) not in (None,''):result[key]=_text(method.get(key),256)
    result.update(display_metadata(raw))
    if isinstance(raw.get('requiresResolvedFileListing'),bool):result['requires_resolved_file_listing']=raw['requiresResolvedFileListing']
    # GameSourceHub (0.1.174+) says ``completeness: partial`` / ``missing_parts`` for a split set with missing volumes.
    partial=bool(raw.get('partial') or method.get('partial') or _dict(method.get('multipart')).get('partial') or str(raw.get('completeness') or '').casefold()=='partial' or _rows(raw.get('missing_parts')) or [x for x in (raw.get('missing_parts') or []) if isinstance(x,int)])
    if partial or selection_blocked(raw) or selection_blocked(method) or raw.get('readiness') in {'unavailable','interactive','broken'} or raw.get('code')=='incomplete_listing':result['partial']=True
    parts=[];missing_required=False
    for index,part in enumerate(_part_rows(raw) or _part_rows(method)):
        if not isinstance(part,dict):continue
        if part.get('required') is False:continue
        if selection_blocked(part):missing_required=True
        if part.get('readiness') in {'unavailable','interactive','broken'}:missing_required=True
        if part.get('selection') not in (None,'one'):missing_required=True
        mirrors=_refs(part,lookup,{**inherited,**result})
        if not mirrors:missing_required=True;continue
        row={'part_id':_text(part.get('part_id') or part.get('id') or part.get('index') or index+1,64),'required':True,'mirrors':mirrors}
        filename=_text(part.get('filename') or part.get('name') or mirrors[0].get('filename'),255)
        if filename:row['filename']=filename
        checksum=_text(part.get('checksum') or mirrors[0].get('checksum'),160)
        if checksum:row['checksum']=checksum
        size=known_part_size({**part,'mirrors':mirrors})
        if size is not None:row['size_bytes']=size
        parts.append(row)
    if missing_required:result['partial']=True
    if not parts:
        mirrors=_refs(method,lookup,{**inherited,**result}) or _refs(raw,lookup,{**inherited,**result})
        if mirrors:parts=[{'part_id':'1','required':True,'filename':_text(method.get('filename') or raw.get('filename') or mirrors[0].get('filename'),255),'mirrors':mirrors}]
    if parts:result['parts']=parts
    return result if result.get('parts') else None


_LAST_PACKAGES=(None,None,[])


def structured_download_packages(item,extra=None):
    """Return a bounded canonical topology for 0.1.174 (plus pre-release aliases).

    Releases without a download-options block return at once (the URI lookup used
    to be built for every release, twice per row: ~1.5 s per 15k-release sync), and the
    last result is reused for the second call made on the same row."""
    global _LAST_PACKAGES
    last=_LAST_PACKAGES
    if last[0] is item and last[1] is extra:return last[2]
    block=_options_block(item,extra)
    legacy=_legacy_package_rows(item,extra)
    hydra43=canonical_uri_group_packages(item,extra) if not block and not legacy else []
    if not block and not legacy and not hydra43:
        _LAST_PACKAGES=(item,extra,[]);return []
    if hydra43:
        _LAST_PACKAGES=(item,extra,hydra43);return hydra43
    result=_structured_download_packages(item,extra,block)
    _LAST_PACKAGES=(item,extra,result)
    return result


def _structured_download_packages(item,extra,block):
    lookup=_uri_lookup(item);best=_text(block.get('best_option_id'),128);packages=[];by_id={}
    options=_rows(block.get('options'))
    for index,raw in enumerate(options[:128]):
        if not isinstance(raw,dict):continue
        package=_dict(raw.get('package'));option_id=_text(raw.get('option_id') or raw.get('id') or f'option-{index+1}',128)
        pkg_id=_text(package.get('package_id') or package.get('id') or raw.get('package_id') or option_id,128)
        pkg=by_id.get(pkg_id)
        if pkg is None:
            pkg={'package_id':pkg_id,'methods':[]};by_id[pkg_id]=pkg;packages.append(pkg)
        for key in PACKAGE_TEXT_KEYS:
            value=package.get(key) if package.get(key) not in (None,'') else raw.get(key)
            if value not in (None,''):pkg[key]=_text(value,256)
        value=package.get('requires_existing_game') if isinstance(package.get('requires_existing_game'),bool) else raw.get('requires_existing_game')
        if isinstance(value,bool):pkg['requires_existing_game']=value
        method=_normal_method(raw,lookup,pkg,option_id)
        if method:
            method['gsh_topology_display_v1']=block.get('display_contract_version')==1
            method['option_id']=option_id
            if option_id==best:method['preferred']=True
            pkg['methods'].append(method)
    if packages:return [p for p in packages if p.get('methods')][:64]
    # Tolerate early 0.1.174 development snapshots that nested packages/methods.
    for pindex,raw_pkg in enumerate(_legacy_package_rows(item,extra)[:64]):
        if not isinstance(raw_pkg,dict):continue
        pkg={'package_id':_text(raw_pkg.get('package_id') or raw_pkg.get('id') or f'p{pindex+1}',128),'methods':[]}
        for key in PACKAGE_TEXT_KEYS:
            if raw_pkg.get(key) not in (None,''):pkg[key]=_text(raw_pkg.get(key),256)
        if isinstance(raw_pkg.get('requires_existing_game'),bool):pkg['requires_existing_game']=raw_pkg['requires_existing_game']
        methods=next((_rows(raw_pkg.get(k)) for k in ('methods','download_methods','transports','alternatives') if _rows(raw_pkg.get(k))),[])
        for mindex,raw_method in enumerate(methods[:32]):
            if not isinstance(raw_method,dict):continue
            method=_normal_method(raw_method,lookup,pkg,_text(raw_method.get('method_id') or raw_method.get('id') or f'm{mindex+1}',128))
            if method:pkg['methods'].append(method)
        if pkg['methods']:packages.append(pkg)
    return packages[:64]


def package_content_kind(value):
    kind=_text(value,64).casefold().replace('-','_')
    if kind in {'full_game','standalone','game','base_game'}:return 'full'
    if kind in {'update','hotfix','patch','delta'}:return 'update'
    if kind in {'dlc','language_pack','bonus_content','dependency'}:return kind
    return 'unknown'


def _part_urls(part):return [x for x in _rows(part.get('mirrors')) if isinstance(x,dict) and _safe_url(x.get('url'))]
def _method_kind(method,parts):
    declared=_text(method.get('kind') or method.get('transport') or method.get('type'),32).casefold();urls=[x.get('url','') for p in parts for x in _part_urls(p)]
    if declared in {'torrent','magnet'} or any(str(x).casefold().startswith('magnet:') or str(x).casefold().split('?',1)[0].endswith('.torrent') for x in urls):return 'torrent'
    return 'http'


def structured_method_variants(base,row,base_id):
    packages=_rows(row.get('download_packages'));out=[]
    for pkg in packages:
        if not isinstance(pkg,dict):continue
        for method in _rows(pkg.get('methods')):
            if not isinstance(method,dict) or method.get('partial'):continue
            parts=_rows(method.get('parts'))
            if not parts:continue
            kind=_method_kind(method,parts);pkg_id=_text(pkg.get('package_id'),128) or 'package';mid=_text(method.get('method_id'),128) or kind
            option_id=_text(method.get('option_id'),128);token=hashlib.sha1(f'{pkg_id}|{mid}|{option_id}'.encode()).hexdigest()[:10];variant=f'pkg-{token}';item=dict(base)
            inherited={k:pkg[k] for k in (*PACKAGE_TEXT_KEYS,'requires_existing_game') if k in pkg}
            if inherited.get('package_type'):inherited['content_kind']=package_content_kind(inherited['package_type'])
            label=_text(method.get('label'),96) or ('Torrent' if kind=='torrent' else 'Direct')
            if kind=='torrent':
                descriptors=[x for p in parts for x in _part_urls(p) if str(x.get('url') or '').casefold().startswith('magnet:') or str(x.get('url') or '').casefold().split('?',1)[0].endswith('.torrent')]
                if not descriptors:continue
                selected=descriptors[0];item.update(inherited);item.update({'id':f'{base_id}::method:{variant}','base_id':base_id,'variant_id':variant,'method_label':f'{label} · qBittorrent','method_uri_count':len(descriptors),'method_file_count':1,'kind':'torrent','transport':'magnet' if str(selected['url']).casefold().startswith('magnet:') else 'torrent-url','uri':selected['url'],'download_uris':descriptors,'method_hosts':[],'package_id':pkg_id,'gsh_method_id':mid,'gsh_option_id':option_id,'gsh_preferred':bool(method.get('preferred')),'executable':False})
            else:
                direct_parts=[];descriptors=[]
                for p in parts:
                    mirrors=[x for x in _part_urls(p) if str(x.get('url') or '').casefold().startswith('https://') and str(x.get('download_readiness') or method.get('download_readiness') or '').casefold() not in {'runtime','resolver','interactive','broken','unavailable'}]
                    if not mirrors:direct_parts=[];break
                    expected=_text(p.get('checksum') or mirrors[0].get('checksum'),160);mirrors=[x for x in mirrors if not expected or not x.get('checksum') or _text(x.get('checksum'),160).casefold()==expected.casefold()]
                    if not mirrors:direct_parts=[];break
                    descriptors.extend(mirrors);first=mirrors[0];pr={'url':first['url'],'filename':_text(p.get('filename') or first.get('filename'),255) or 'download.bin'}
                    pr.update(gsh_group_id=_text(p.get('part_id'),64),uri_id=_text(first.get('uri_id'),256))
                    if len(mirrors)>1:pr['mirrors']=[x['url'] for x in mirrors[1:]]
                    checksum=_text(p.get('checksum') or first.get('checksum'),160)
                    if checksum:pr['checksum']=checksum
                    if p.get('size_bytes') is not None:pr['size_bytes']=p['size_bytes']
                    direct_parts.append(pr)
                if not direct_parts:continue
                hosts=list(dict.fromkeys([_text(x.get('host') or urllib.parse.urlsplit(x['url']).hostname,80) for x in descriptors if _text(x.get('host') or urllib.parse.urlsplit(x['url']).hostname,80)]))[:8]
                item.update(inherited);item.update({'id':f'{base_id}::method:{variant}','base_id':base_id,'variant_id':variant,'method_label':f'{label} · '+('multipart' if len(direct_parts)>1 else 'HTTP'),'method_uri_count':len(descriptors),'method_file_count':len(direct_parts),'kind':'http','transport':'http-multipart' if len(direct_parts)>1 else 'http','parts':direct_parts,'url':direct_parts[0]['url'],'filename':direct_parts[0]['filename'],'download_uris':descriptors,'method_hosts':hosts,'package_id':pkg_id,'gsh_method_id':mid,'gsh_option_id':option_id,'gsh_preferred':bool(method.get('preferred')),'executable':False})
            state=_text(method.get('download_readiness'),32).casefold()
            if not state and kind=='http' and all(_text(x.get('download_readiness'),32).casefold() in {'','ready'} for p in parts for x in _part_urls(p)):state='ready'
            if kind=='http' and all(p.get('size_bytes') is not None for p in direct_parts):item['size_bytes']=sum(p['size_bytes'] for p in direct_parts)
            if state:item['download_readiness']=state
            out.append(item)
    return sorted(out,key=lambda x:(not bool(x.get('gsh_preferred')),))
