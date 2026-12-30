"""GameSourceHub-aware catalogue artwork resolution and progressive prefetch."""
import asyncio
from ..core.redaction import redact_text
from ..core.artwork_roles import ArtworkProjection, merge_artwork


class InstallationMediaMixin:
    async def _catalog_media_urls(self,entry,kinds):
     art=entry.get('artwork') if isinstance(entry.get('artwork'),dict) else {};urls=ArtworkProjection();urls.update({k:str(art.get(k) or '') for k in kinds});urls.metadata=dict(entry.get('artwork_meta') or {});state='none';provider=''
     try:
      services=await asyncio.to_thread(self.catalog.media_services_for_entry,entry) if hasattr(self.catalog,'media_services_for_entry') and getattr(self,'gsh_media',None) else []
      for candidate in services[:4]:
       resolved=await asyncio.to_thread(self.gsh_media.resolve,candidate.get('service') or {},candidate.get('canonical_game_id') or '')
       state=str(resolved.get('state') or state);candidate_art=resolved.get('artwork') if isinstance(resolved.get('artwork'),dict) else {}
       if any(candidate_art.get(k) for k in kinds):
        provider=str(candidate.get('provider') or provider)
        merged=merge_artwork({'artwork':urls,'artwork_meta':urls.metadata,'artwork_manual':entry.get('artwork_manual') or []},resolved)
        urls.update({k:str(merged['artwork'].get(k) or '') for k in kinds});urls.metadata=merged['artwork_meta']
        if all(urls.get(k) for k in kinds):break
     except Exception as ex:
      state='error';await asyncio.to_thread(self.logs.add,'warning',f'[gsh-media] resolve catalog={entry.get("id")!r}: {redact_text(ex)}')
     return urls,state,provider

    async def catalog_artwork(self,catalog_id,kind,known_key='',only_missing=False,account_id=0,app_id=0):
     from ..services.catalog_artwork import serve_catalog_artwork
     e=await asyncio.to_thread(self.catalog.get,catalog_id)
     if not e:return {'ok':False,'error':'Catalog entry not found'}
     kind=str(kind or '').strip().casefold()
     if kind not in {'cover','hero','logo','header','icon'}:return {'ok':False,'error':'Artwork kind invalid'}
     return await serve_catalog_artwork(self,e,kind,known_key,only_missing,account_id,InstallationMediaMixin._catalog_media_urls,app_id)

    async def prefetch_catalog_media(self,catalog_id,kinds=None):
     """Warm only media requested by the active UI; never return base64 over RPC."""
     e=await asyncio.to_thread(self.catalog.get,catalog_id)
     if not e:return {'ok':False,'error':'Catalog entry not found','cached':[],'missing':[],'failed':[]}
     allowed={'cover','hero','logo','header','icon'};requested=[]
     for raw in (kinds if isinstance(kinds,list) else ['hero','header','logo']):
      k=str(raw or '').strip().casefold()
      if k in allowed and k not in requested:requested.append(k)
     requested=requested[:4]
     if not requested:return {'ok':True,'cached':[],'missing':[],'failed':[]}
     urls,state,provider=await InstallationMediaMixin._catalog_media_urls(self,e,requested);sem=asyncio.Semaphore(2)
     async def one(kind):
      url=str(urls.get(kind) or '')
      if not url:return kind,'missing'
      if getattr(self.artwork,'recently_failed',lambda _u:False)(url):return kind,'failed'
      try:
       async with sem:
        cache=await asyncio.wait_for(self.artwork.fetch('catalog-'+str(catalog_id),{kind:url},allow_webp=True,budget=10.0),timeout=14.0)
       return kind,'cached' if cache.get(kind) else 'failed'
      except Exception:return kind,'failed'
     rows=await asyncio.gather(*(one(k) for k in requested));out={'cached':[],'missing':[],'failed':[]}
     for kind,status in rows:out[status].append(kind)
     return {'ok':not out['failed'],'requested':requested,**out,'media_service':bool(provider),'media_provider':provider,'media_state':state}

    def gamesourcehub_media_status(self):
     info=self.catalog.info();providers=info.get('providers') if isinstance(info,dict) else {};services=[]
     for pid,row in (providers or {}).items():
      svc=row.get('media_service') if isinstance(row,dict) else None
      if isinstance(svc,dict) and svc.get('base_url'):services.append({'provider':str(pid),'schema':svc.get('schema'),'base_url':svc.get('base_url')})
     return {**self.gsh_media.status(),'configured':bool(services),'services':services[:16]}
