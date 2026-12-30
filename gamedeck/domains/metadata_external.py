import asyncio
from ..core.redaction import redact_text
from .metadata_gsh_batch import gsh_metadata_patches
from ..core.catalog_metadata_deferred import defer_metadata
from ..core.i18n import tr


class MetadataExternalMixin:
  @staticmethod
  def _merge_external_metadata(existing,incoming):
   """Fill gaps from IGDB/PCGW without overwriting better source/Steam metadata."""
   old=dict(existing or {});new=dict(incoming or {});out=dict(old)
   old_method=str(old.get('match_method') or '').casefold();replace=old_method in ('igdb','pcgamingwiki')
   missing=lambda v:v is None or v=='' or v==[] or v=={}
   provenance={'match_method','match_score','matched_name','igdb_id'}
   for k,v in new.items():
    if missing(v):continue
    if k in provenance:
     if replace or missing(out.get(k)):out[k]=v
    elif replace or missing(out.get(k)):out[k]=v
   if new.get('match_method'):
    out['external_match_method']=new.get('match_method')
    if new.get('match_score') not in (None,''):out['external_match_score']=new.get('match_score')
    if new.get('matched_name'):out['external_matched_name']=new.get('matched_name')
    if new.get('igdb_id') not in (None,''):out['igdb_id']=new.get('igdb_id')
   return out

  @staticmethod
  def _external_title_patch(result):
   meta=dict((result or {}).get('metadata') or {});name=str(meta.get('name') or '').strip()
   try:score=float(meta.get('match_score') or 0)
   except (TypeError,ValueError):score=0.0
   if name and score>=.94:return {'title':name,'origin':str((result or {}).get('source') or 'external'),'score':score,'min_score':.94}
   return None

  def enrich_catalog_external(self,catalog_id,force=True):
   e=self.catalog.get(catalog_id)
   if not e:return {'ok':False,'error':'Catalog entry not found'}
   # On-demand (force=False) first consumes the local GSH metadata index.
   # Do not contact IGDB when GSH already has the missing genres/description.
   if not force and self._needs_external_facts(e):
    patches=gsh_metadata_patches(self,[e])
    patch=patches.get(str(catalog_id))
    if patch:
     defer_metadata(self.catalog,catalog_id,patch)  # Shown at once, written with what the next sheets bring
     e={**e,'enrichment':{**dict(e.get('enrichment') or {}),**patch.get('metadata',{})}}
     if not self._needs_external_facts(e):return {'ok':True,'source':'GameSourceHub','metadata':sorted(patch.get('metadata') or {})}
   if not self.external_meta.enabled():return {'ok':False,'error':tr('Infos hors Steam désactivées dans les paramètres du catalogue', 'Non-Steam info disabled in the catalogue settings')}
   # On-demand (force=False) only fills incomplete cards. It honours the
   # provider negative cache/backoff and never silently renames a GSH title.
   if not force and not self._needs_external_facts(e):return {'ok':True,'already':True}
   try:x=self.external_meta.lookup(dict(e),force=force,bulk=not force)
   except TypeError:x=self.external_meta.lookup(dict(e),force=force)
   self.external_meta.save()
   if not x:return {'ok':False,'error':tr('Aucune correspondance fiable trouvée (IGDB puis PCGamingWiki)', 'No reliable match found (IGDB then PCGamingWiki)')}
   patch={'metadata':self._merge_external_metadata(e.get('enrichment') or {},x.get('metadata') or {})}
   # apply_metadata_batch renames a game from metadata.name + high match_score;
   # a passive lookup must not rename the canonical title silently.
   if not force:
    patch['metadata'].pop('name',None);patch['metadata'].pop('match_score',None)
   mt=self._external_title_patch(x) if force else None
   if mt:patch['matched_title']=mt
   if x.get('artwork'):patch['artwork']={**x['artwork'],**dict(e.get('artwork') or {})}
   if x.get('steam_appid') and not e.get('store_appid'):patch['store_appid']=int(x['steam_appid'])
   if force:self.catalog.apply_metadata_batch({catalog_id:patch})  # asked for by the player: written now
   else:defer_metadata(self.catalog,catalog_id,patch)
   return {'ok':True,'source':x.get('source'),'name':(x.get('metadata') or {}).get('name'),'steam_appid':patch.get('store_appid'),'artwork':sorted((x.get('artwork') or {}).keys())}

  def test_external_metadata(self):return self.external_meta.probe()

  def steamgriddb_status(self):return self.steamgriddb.status()
  def steamgriddb_test(self):return self.steamgriddb.test()

  async def enrich_catalog_sgdb(self,catalog_id):
   e=await asyncio.to_thread(self.catalog.get,catalog_id)
   if not e:return {'ok':False,'error':'Catalog entry not found'}
   settings=await asyncio.to_thread(self.settings.get)
   if settings.get('steamgriddb_enabled') is False:return {'ok':False,'error':tr('SteamGridDB désactivé', 'SteamGridDB disabled')}
   try:r=await asyncio.to_thread(self.steamgriddb.resolve,e,.90)
   except Exception as ex:return {'ok':False,'error':redact_text(ex)}
   if not r.get('ok'):return r
   art=r.get('artwork') or {}
   if art:
    current=dict(e.get('artwork') or {});current.update(art);await asyncio.to_thread(self.catalog.set_artwork,catalog_id,current,list(art))
   if float(r.get('score') or 0)>=.90:
    await asyncio.to_thread(self.catalog.apply_metadata_batch,{catalog_id:{'sgdb_game_id':r.get('game_id'),'matched_title':{'title':r.get('name'),'origin':'steamgriddb','score':float(r.get('score') or 0),'min_score':.90}}})
   return {'ok':True,'name':r.get('name'),'score':r.get('score'),'artwork':art,'game_id':r.get('game_id')}
