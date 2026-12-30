"""Bounded image-role projection and merge; dimensions are never guessed or fetched."""
import urllib.parse
import re

ROLES = {'portrait':'cover','grid':'cover','poster':'cover','cover':'cover','background':'hero',
         'backdrop':'hero','wide':'hero','hero':'hero','banner':'header','header':'header','logo':'logo','icon':'icon'}


class ArtworkProjection(dict):
    """Backward-compatible URL mapping with separately persisted role evidence."""
    def __init__(self):
        super().__init__()
        self.metadata = {}


def https_image(value, origin=''):
    if not isinstance(value,str) or len(value)>4096 or any(ord(c)<=32 for c in value):return ''
    try:
        url=urllib.parse.urljoin(origin+'/',value)
        p=urllib.parse.urlsplit(url)
        return url if p.scheme=='https' and p.hostname and p.username is None and p.password is None else ''
    except ValueError:return ''


def score(kind, meta):
    if meta.get('manual') is True:return 100
    role=ROLES.get(str(meta.get('role') or '').lower(),'')
    if role and role!=kind:return -1
    if kind=='cover' and meta.get('width') and meta.get('height'):
        if meta['width']>meta['height']:return 0
        return 4
    return (3 if role==kind else 1)-(1 if meta.get('role_quality')=='fallback' else 0)


def _each(raw):
    """A value, or each value of a list of them, twelve at most at each level."""
    if isinstance(raw,list):
        for item in raw[:12]:yield from _each(item)
    else:yield raw


def project_artwork(doc, url_for=https_image):
    out=ArtworkProjection()
    if not isinstance(doc,dict):return out
    # `put` called itself for a list. A nested function that names itself is a reference cycle: it kept `out`
    # and `doc` alive after each call until a full collection — which is put off during a synchronisation, then never
    # made for objects frozen with the catalogue. 52 000 projections stayed after each refresh (300 MB, measured).
    def put(slot, given):
        for raw in _each(given):
            value=raw if isinstance(raw,dict) else {}
            url=url_for(value.get('url') or value.get('href') or value.get('path') or value.get('assetUrl') or raw)
            if not url:continue
            known=(doc.get('artwork_meta') or {}).get(slot,{}) if isinstance(doc.get('artwork_meta'),dict) else {}
            if not isinstance(known,dict) or known.get('url') not in (None,url):known={}
            meta={k:value.get(k,known.get(k)) for k in ('role','catalogRole','role_quality','provider','manual','key','revision','content_sha256','width','height')}
            meta={k:v for k,v in meta.items() if (k=='manual' and isinstance(v,bool)) or (k in {'width','height'} and isinstance(v,int) and not isinstance(v,bool) and 0<v<=100000) or (k not in {'manual','width','height'} and isinstance(v,str) and 0<len(v)<=256)}
            role=ROLES.get(str(meta.get('role') or value.get('kind') or value.get('type') or '').lower())
            kind=ROLES.get(str(slot or '').lower())
            if meta.get('manual') is not True:kind=role or kind
            if not kind:continue
            if meta:meta.update(url=url,role=role or ROLES.get(str(meta.get('role') or '').lower()) or kind)
            if re.fullmatch('[0-9a-f]{64}',str(meta.get('revision') or '')) and meta.get('key') and meta['key']!=meta['revision']:meta['content_sha256']=meta['revision']
            old=out.metadata.get(kind,{})
            if kind in out and score(kind,meta)<=score(kind,old):continue
            if score(kind,meta)<0:continue
            out[kind]=url
            if meta:out.metadata[kind]=meta
    for name in ('artwork','media','images','assets'):
        container=doc.get(name)
        if isinstance(container,dict):
            for slot,raw in list(container.items())[:32]:put(slot,raw)
        elif isinstance(container,list):
            for raw in container[:32]:
                if isinstance(raw,dict):put(raw.get('slot') or raw.get('role') or raw.get('kind'),raw)
    for name,slot in [('cover_portrait','cover'),('cover','cover'),('cover_url','cover'),('media_cover_path','cover'),('banner','header'),('header','header'),('hero','hero'),('background','hero'),('media_background_path','hero'),('logo','logo'),('icon','icon')]:
        put(slot,doc.get(name))
    for raw in (doc.get('artworks') or [])[:8] if isinstance(doc.get('artworks'),list) else []:
        if not isinstance(raw,dict):continue
        if ROLES.get(str(raw.get('role') or '').lower()) in {'hero','header'}:put('hero',raw)
        elif isinstance(raw.get('width'),int) and isinstance(raw.get('height'),int) and raw['height']>0 and raw['width']/raw['height']>=1.3:
            put('hero',raw);put('header',raw)
    return out


def merge_artwork(current, incoming):
    urls=dict(current.get('artwork') or {});metadata=dict(current.get('artwork_meta') or {})
    other=incoming.get('artwork') or {};other_meta=incoming.get('artwork_meta') or {}
    manual=set(current.get('artwork_manual') or [])
    for kind,url in other.items():
        if kind not in ROLES or not isinstance(url,str):continue
        old=metadata.get(kind,{})
        new=other_meta.get(kind,{})
        if old.get('url') not in (None,urls.get(kind)):old={}
        if new.get('url') not in (None,url):new={}
        if kind in manual or score(kind,old)>score(kind,new):continue
        if score(kind,new)<0:continue
        urls[kind]=url
        if new:metadata[kind]=dict(new)
        else:metadata.pop(kind,None)
    return {'artwork':urls,'artwork_meta':metadata}


def metadata_for_urls(urls, records):
    out={}
    for record in records:
        for kind,meta in (record.get('artwork_meta') or {}).items():
            if kind not in out and isinstance(meta,dict) and urls.get(kind)==(record.get('artwork') or {}).get(kind) and meta.get('url') in (None,urls.get(kind)):
                out[kind]=dict(meta)
    return out


def apply_artwork_patch(current, patch):
    art=project_artwork(patch)
    merged=merge_artwork(current,{'artwork':dict(art),'artwork_meta':art.metadata})
    changed=False
    for key in ('artwork','artwork_meta'):
        if merged[key]!=current.get(key,{}) and (merged[key] or key in current):
            current[key]=merged[key];changed=True
    return changed
