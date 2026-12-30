import asyncio, hashlib, time, threading, urllib.parse
from pathlib import Path
from .base import Provider
from ..core.secure_fetch import fetch_json_large
from .manager_shared import REMOTE_CATALOG_MAX_BYTES, REMOTE_CATALOG_TIMEOUT
from .source_down import named
from .hydra_uri_groups import canonical_uri_group_methods, host_label, uri_group_summary, url_kind
from ..core.direct_hoster import can_resolve_known_hoster


def _uri_filename(url):
    frag=url.split('#',1)[1] if '#' in url else ''
    if frag and '.' in frag and '=' not in frag and not frag.casefold().startswith('http'):return urllib.parse.unquote(frag).rsplit('/',1)[-1]
    return urllib.parse.unquote(url.split('#',1)[0].split('?',1)[0].rstrip('/').rsplit('/',1)[-1]) or 'download.bin'
from ..core.release_metadata import parse_release, extract_release_traits
from ..core.catalog_perf import catalog_worker_guard

class HydraCompatProvider(Provider):
    """Generic compatibility reader for Hydra-style JSON catalogues.

    Metadata is normalized independently from the source website. Transport
    descriptors may be HTTPS artifacts, magnet URIs or HTTPS .torrent URLs.
    """
    def __init__(self,cfg):
        self.id=cfg["id"];self.name=cfg.get("name",self.id);self.url=cfg["url"];self.enabled=cfg.get("enabled",True);self._items=[];self._fetched=0;self._cache_lock=threading.RLock()
    def describe(self):return {"id":self.id,"name":self.name,"enabled":self.enabled,"url":self.url,"type":"hydra"}
    async def refresh(self):
        if not self.url.startswith("https://"):raise ValueError("HTTPS required")
        doc=await asyncio.to_thread(self._fetch)
        if isinstance(doc,list):
            items=doc
        elif isinstance(doc,dict):
            items=None
            for key in ("downloads", "games", "items"):
                value=doc.get(key)
                if isinstance(value,list):
                    items=value
                    break
            if items is None:
                raise ValueError("Unsupported Hydra items container")
            if self.name==self.id and isinstance(doc.get("name"),str):
                self.name=doc.get("name") or self.name
        else:raise ValueError("Unsupported Hydra JSON root")
        raw_items=items
        items=[x for x in raw_items if isinstance(x,dict)]
        if raw_items and not items:
            raise ValueError("Hydra items contain no valid object rows")
        with self._cache_lock:
            self._items=items;self._fetched=time.time();self._parsed_cache=None
    def _fetch(self):
        doc,_=fetch_json_large(self.url,headers={"User-Agent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 GameDeck/2.2","Accept":"application/json, text/plain, */*","Accept-Encoding":"identity"},timeout=REMOTE_CATALOG_TIMEOUT,max_bytes=REMOTE_CATALOG_MAX_BYTES)
        return doc
    def _stale(self):return not self._items or time.time()-self._fetched>600
    def _meta(self,x):return parse_release(x)
    def _id(self,x,i=0):
        explicit=x.get("id") or x.get("objectId") or x.get("slug")
        if explicit:return str(explicit)
        m=self._meta(x);token=m['uri']
        if not token:
            methods=canonical_uri_group_methods(x)
            token='|'.join(str(d.get('url') or '') for method in methods for part in method.get('parts') or [] for d in part.get('mirrors') or [])[:16384]
        return "h-"+hashlib.sha1(f"{m['release_title']}|{token}".encode()).hexdigest()[:12]
    def _recipe(self,x,m=None):
        m=m or self._meta(x)
        r=x.get("install") if isinstance(x.get("install"),dict) else {}
        kind=str(r.get("kind") or "auto");runner=str(r.get("runner") or m.get("runner_hint") or "auto");entry=str(r.get("entry") or "")
        if kind not in {"auto","portable","archive","windows-installer","script","manual"}:kind="auto"
        if runner not in {"auto","native","wine","proton","umu"}:runner="auto"
        if entry and (Path(entry).is_absolute() or ".." in Path(entry).parts):entry=""
        return {"kind":kind,"runner":runner,"entry":entry,"umu_gameid":str(r.get("umu_gameid") or x.get("umu_gameid") or "")[:128],"store":str(r.get("store") or x.get("store") or "")[:64]}
    def _row(self,x,i):
        m=self._meta(x);uri=m["uri"];group_summary=uri_group_summary(x)
        traits=extract_release_traits(str(x.get("title") or x.get("name") or ""),x,{"origin_source":self.name,"provider_name":self.name})
        kind="torrent" if uri.startswith("magnet:") or (uri.startswith("https://") and uri.lower().split("?")[0].endswith(".torrent")) else "http" if uri.startswith("https://") else "metadata"
        transport="magnet" if uri.startswith("magnet:") else "torrent-url" if kind=="torrent" else "http" if kind=="http" else "metadata"
        if group_summary and kind=='metadata':
            methods=group_summary.get('methods') or []
            kind='torrent' if methods and set(methods)=={'torrent'} else 'http' if 'direct' in methods else 'metadata'
            transport='hydra43-groups' if kind!='metadata' else 'metadata'
        seeders=None
        for value in (x.get("seeders"),x.get("seeds"),x.get("num_seeds")):
            try:
                if value is not None and int(value)>=0:seeders=int(value);break
            except (TypeError,ValueError):pass
        external_ids=dict(x.get("external_ids") or x.get("externalIds") or {}) if isinstance(x.get("external_ids") or x.get("externalIds") or {},dict) else {}
        steam_appid=x.get("steam_appid") or x.get("steamAppId") or x.get("steam_app_id") or external_ids.get("steam_appid") or external_ids.get("steam")
        try: steam_appid=int(steam_appid) if steam_appid not in (None,"") else None
        except (TypeError,ValueError): steam_appid=None
        screenshots=x.get("screenshots") if isinstance(x.get("screenshots"),list) else []
        return {
            "provider":self.id,"id":self._id(x,i),"title":m["title"],"identity_title":m.get("identity_title") or m["title"],"release_title":m["release_title"],
            "search_titles":m["search_titles"],"version":m["version"],"description":x.get("description") or "",
            "artwork":m["artwork"],"screenshots":screenshots[:24],"external_ids":external_ids,"steam_appid":steam_appid,"store_appid":steam_appid,"kind":kind,"transport":transport,"transport_fingerprint":m.get("transport_fingerprint") or "","identity_unreliable":bool(m.get("identity_unreliable")),"install":self._recipe(x,m),
            "compat":"hydra","size_bytes":m["size_bytes"],"upload_date":m["upload_date"],
            "seeders":seeders,
            **({'hydra43_uri_groups':True,'hydra43_group_count':group_summary.get('group_count',0),'hydra43_complete_method_count':group_summary.get('complete_method_count',0),'download_options_summary':{'schema':'hydra-4.3-uri-groups','option_count':group_summary.get('complete_method_count',0),'methods':group_summary.get('methods',[])}} if group_summary else {}),
            "filename_hint":m["filename_hint"],"tags":m["tags"],
            "origin_source":self.name,**traits,
        }
    def _parsed(self):
        """Normalised rows + lowercase haystacks, rebuilt only when the feed changes.

        Every search (and every catalogue sync) used to re-run release parsing on the
        whole feed inside the asyncio loop: ~0.9 s per keystroke for a 10 000-entry
        Hydra source, freezing every other GameDeck RPC meanwhile."""
        with self._cache_lock:
            key=(id(self._items),self._fetched,len(self._items))
            cached=getattr(self,"_parsed_cache",None)
            if cached and cached[0]==key:return cached[1]
            # Parsing/normalising a cold 10k+ feed is CPU-heavy worker work.  Keep
            # cyclic GC from stopping the Decky loop and tighten the process thread
            # switch interval for the duration, just like the catalogue merge.
            with catalog_worker_guard():
                rows=[]
                # Some release-title regexes/C helpers can hold the GIL longer than
                # Python's thread switch interval. Yield between small batches so a
                # 10k+ Hydra cold parse cannot starve Decky's asyncio/controller loop.
                for i,x in enumerate(self._items):
                    rows.append(self._row(x,i))
                    if (i & 15) == 15:
                        time.sleep(0.0001)
            # Exact duplicate torrents exist in real Hydra feeds under different forum titles.
            # Give every occurrence the same catalogue identity while retaining each source id
            # long enough for CatalogService to absorb/migrate historical aliases.
            by_fp={}
            for i,row in enumerate(rows):
                fp=str(row.get("transport_fingerprint") or "")
                if fp:by_fp.setdefault(fp,[]).append(row)
                if (i & 511) == 511: time.sleep(0)
            for dupes in by_fp.values():
                if len(dupes)<2:continue
                usable=[r for r in dupes if not r.get("identity_unreliable")] or dupes
                canonical=min(usable,key=lambda r:(len(str(r.get("identity_title") or r.get("title") or "").split()),len(str(r.get("identity_title") or r.get("title") or ""))))
                identity=str(canonical.get("identity_title") or canonical.get("title") or "").strip()
                if not identity:continue
                for row in dupes:
                    previous=str(row.get("identity_title") or row.get("title") or "").strip()
                    row["identity_title"]=identity
                    # An exact duplicate payload with one good row repairs an otherwise
                    # anonymous alias: the transport proves they refer to the same bytes.
                    row["identity_unreliable"]=bool(canonical.get("identity_unreliable"))
                    searches=list(row.get("search_titles") or [])
                    for candidate in (identity,previous):
                        if candidate and candidate.casefold() not in {str(v).casefold() for v in searches}:searches.append(candidate)
                    row["search_titles"]=searches
            pairs=[]
            for i,row in enumerate(rows):
                pairs.append((row," ".join([row["title"],row["release_title"],*row.get("search_titles",[])]).casefold()))
                if (i & 511) == 511: time.sleep(0)
            self._parsed_cache=(key,pairs)
            return pairs
    def _search_rows(self,q):
        needle=str(q or "").casefold().strip()
        pairs=self._parsed()
        # Filtering/copying 10k+ cached rows is CPU work too.  to_thread() alone is
        # not enough because dict copies still compete for the GIL; yield in bounded
        # batches so the controller/event-loop thread cannot be starved.
        out=[]
        with catalog_worker_guard():
            for i,(row,hay) in enumerate(pairs):
                if not needle or needle in hay:
                    out.append(dict(row))
                if (i & 31) == 31:
                    time.sleep(0)
        return out
    async def search(self,q):
        if self._stale():
            try:await self.refresh()
            except Exception:
                if not self._items:return []
        return await asyncio.to_thread(self._search_rows,q)
    @staticmethod
    def _base(row):
        base={k:row.get(k) for k in ("provider","id","title","identity_title","release_title","search_titles","version","description","artwork","screenshots","external_ids","steam_appid","store_appid","install","size_bytes","upload_date","filename_hint","tags","content_kind","origin_source","download_options_summary","hydra43_uri_groups","hydra43_group_count","hydra43_complete_method_count")};base["umu_gameid"]=row.get("install",{}).get("umu_gameid") or "";base["store"]=row.get("install",{}).get("store") or "";return base
    def _standalone_variants(self,x,base,base_id,grouped):
        """``uris`` next to ``uriGroups`` (Hydra puts the magnet there) stay methods.

        an earlier version returned only the grouped hoster methods, so a FitGirl entry lost its torrent."""
        out=[]
        for n,raw in enumerate(list(x.get('uris') or [])[:32]):
            url=str((raw.get('url') if isinstance(raw,dict) else raw) or '').strip()
            if not url or url in grouped:continue
            klass=url_kind(url,raw.get('kind') if isinstance(raw,dict) else '')
            vid=f'hydra43-uri-{n+1}'
            common={**base,'id':f'{base_id}::method:{vid}','base_id':base_id,'variant_id':vid,'method_uri_count':1,'method_file_count':1,'hydra43_compatible':True}
            if klass=='torrent' and (url.startswith('magnet:') or url.startswith('https://')):
                out.append({**common,'kind':'torrent','transport':'magnet' if url.startswith('magnet:') else 'torrent-url','uri':url,'method_label':'Torrent','method_hosts':[],'runner':base['install'].get('runner','auto')})
            elif url.startswith('https://') and (klass=='direct' or (klass=='resolver' and can_resolve_known_hoster(url))):
                name=(raw.get('filename') if isinstance(raw,dict) else '') or x.get('filename') or _uri_filename(url)
                label=host_label(url)
                out.append({**common,'kind':'http','transport':'http','url':url,'filename':str(name)[:255],'method_label':f'Direct · {label}','method_hosts':[label],'runner':base['install'].get('runner','native'),'executable':bool(x.get('executable',False))})
        return out
    def _hydra43_variants(self,x,i):
        methods=canonical_uri_group_methods(x)
        if not methods:return []
        row=self._row(x,i);base_id=str(row.get('id') or self._id(x,i));base=self._base(row)
        grouped={str(d.get('url') or '') for m in methods for p in m.get('parts') or [] for d in p.get('mirrors') or []}
        out=self._standalone_variants(x,base,base_id,grouped)
        for mi,method in enumerate(methods):
            parts=list(method.get('parts') or []);kind=str(method.get('kind') or 'direct')
            if kind=='torrent':
                desc=next((d for p in parts for d in p.get('mirrors') or [] if url_kind(d.get('url'),d.get('kind'))=='torrent'),None)
                if not desc:continue
                url=str(desc.get('url') or '');vid=f'hydra43-{mi+1}'
                out.append({**base,'id':f'{base_id}::method:{vid}','base_id':base_id,'variant_id':vid,'kind':'torrent','transport':'magnet' if url.startswith('magnet:') else 'torrent-url','uri':url,'method_label':f"Torrent · {method.get('label') or 'Hydra 4.3'}",'method_file_count':1,'method_uri_count':sum(len(p.get('mirrors') or []) for p in parts),'hydra43_compatible':True,'hydra43_complete':True,'runner':base['install'].get('runner','auto')})
                continue
            direct_parts=[];all_desc=[]
            for pi,part in enumerate(parts):
                usable=[]
                for desc in part.get('mirrors') or []:
                    url=str(desc.get('url') or '');klass=url_kind(url,desc.get('kind'))
                    if klass=='direct' or (klass=='resolver' and can_resolve_known_hoster(url)):usable.append(desc)
                own=(part.get('mirrors') or [None])[0]
                # A hoster method whose own page GameDeck cannot use would silently
                # download from another hoster under the wrong label: the other hoster
                # already has its own method.
                if not usable or usable[0] is not own:direct_parts=[];break
                first=usable[0];filename=str(part.get('filename') or first.get('filename') or _uri_filename(first['url']) or f'part-{pi+1:03d}.bin')[:255]
                pr={'url':first['url'],'filename':filename}
                # aria2 mirrors must be files.  A hoster *page* is only usable after
                # its own resolution, so it is never listed as a byte mirror of a volume.
                first_direct=url_kind(first['url'],first.get('kind'))=='direct'
                mirrors=[d['url'] for d in usable[1:] if first_direct and d.get('url') and d.get('url')!=first['url'] and url_kind(d['url'],d.get('kind'))=='direct']
                if mirrors:pr['mirrors']=mirrors
                checksum=str(part.get('checksum') or first.get('checksum') or '').strip()
                if checksum:pr['checksum']=checksum
                direct_parts.append(pr);all_desc.extend(usable)
            if not direct_parts:continue
            vid=f'hydra43-{mi+1}';label=str(method.get('label') or host_label(direct_parts[0]['url']) or 'Hydra 4.3')
            out.append({**base,'id':f'{base_id}::method:{vid}','base_id':base_id,'variant_id':vid,'kind':'http','transport':'http-multipart' if len(direct_parts)>1 else 'http','url':direct_parts[0]['url'],'filename':direct_parts[0]['filename'],'parts':direct_parts,'download_uris':all_desc,'method_label':f'Direct · {label}'+(f' · {len(direct_parts)} parties' if len(direct_parts)>1 else ''),'method_hosts':[label],'method_file_count':len(direct_parts),'method_uri_count':sum(1+len(p.get('mirrors') or []) for p in direct_parts),'hydra43_compatible':True,'hydra43_complete':True,'runner':base['install'].get('runner','native'),'executable':False})
        return out
    def _resolve_sync(self,gid):
        with self._cache_lock:items=list(self._items)
        raw_gid=str(gid or '');base_gid=raw_gid.split('::method:',1)[0]
        for i,x in enumerate(items):
            if self._id(x,i)!=base_gid:continue
            grouped=self._hydra43_variants(x,i)
            if '::method:' in raw_gid:return next((v for v in grouped if v.get('id')==raw_gid),None)
            if grouped:return grouped[0]
            row=self._row(x,i);m=self._meta(x);uri=m["uri"];base=self._base(row)
            if uri.startswith("magnet:"):return {**base,"kind":"torrent","transport":"magnet","uri":uri,"runner":base["install"].get("runner","auto")}
            if uri.startswith("https://") and uri.lower().split("?")[0].endswith(".torrent"):return {**base,"kind":"torrent","transport":"torrent-url","uri":uri,"runner":base["install"].get("runner","auto")}
            if uri.startswith("https://"):
                klass=url_kind(uri,x.get('kind'))
                if klass=='landing' or (klass=='resolver' and not can_resolve_known_hoster(uri)):return {**base,'kind':'metadata','transport':'metadata','url':uri,'hydra43_incompatible_reason':'landing-page'}
                return {**base,"kind":"http","url":uri,"filename":x.get("filename") or uri.split("?")[0].split("/")[-1] or "download.bin","runner":base["install"].get("runner","native"),"executable":bool(x.get("executable",False))}
            return None
        return None
    async def variants(self,gid):
        if not self._items:await named(self,self.refresh())
        def run():
            with self._cache_lock:items=list(self._items)
            base=str(gid or '').split('::method:',1)[0]
            for i,x in enumerate(items):
                if self._id(x,i)==base:
                    rows=self._hydra43_variants(x,i)
                    if rows:return rows
                    resolved=self._resolve_sync(base)
                    return [resolved] if resolved and str(resolved.get('kind') or '')!='metadata' else []
            return []
        return await asyncio.to_thread(run)
    async def resolve(self,gid):
        if not self._items:await named(self,self.refresh())
        return await asyncio.to_thread(self._resolve_sync,gid)
