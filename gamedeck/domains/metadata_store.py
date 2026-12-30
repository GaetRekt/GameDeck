import asyncio
from ..core.redaction import redact_text
from ..core.runtime_metrics import observed_async
import time


from .metadata_bulk_enrich import MetadataBulkEnrichMixin
from ..core.i18n import tr


class MetadataStoreMixin(MetadataBulkEnrichMixin):
  @observed_async('metadata.store_enrich')
  async def enrich_catalog_store(self,catalog_id,app_id=None):
   settings=await asyncio.to_thread(self.settings.get)
   if settings.get('catalog_store_enrichment') is False:return {'ok':False,'disabled':True,'error':tr('Enrichissement Store désactivé dans les paramètres du catalogue', 'Store enrichment disabled in the catalogue settings')}
   r=await self.store_metadata.enrich(catalog_id,app_id or None,persist=False)
   if not r.get('ok'):return r
   saved=await asyncio.to_thread(self.catalog.set_enrichment,catalog_id,r['store_appid'],r.get('metadata') or {},r.get('artwork') or {},True)
   if not saved.get('ok'):return saved
   return r

  @observed_async('metadata.auto_match')
  async def auto_match_catalog_store(self,catalog_id):
   settings=await asyncio.to_thread(self.settings.get)
   if settings.get('catalog_store_enrichment') is False:return {'ok':False,'disabled':True,'error':tr('Enrichissement Store désactivé dans les paramètres du catalogue', 'Store enrichment disabled in the catalogue settings')}
   r=await self.store_metadata.auto_match(catalog_id)
   if not r.get('matched') or settings.get('steamgriddb_enabled') is False or not self.steamgriddb.status().get('configured'):return r
   try:
    fresh=await asyncio.to_thread(self.catalog.get,catalog_id) or {};sg=await asyncio.to_thread(self.steamgriddb.resolve,fresh)
    if sg.get('ok'):
     patch={}
     if sg.get('game_id') not in (None,''):patch['sgdb_game_id']=sg.get('game_id')
     if sg.get('artwork'):patch['artwork']=dict(sg.get('artwork') or {})
     if patch:await asyncio.to_thread(self.catalog.apply_metadata_batch,{catalog_id:patch})
     r['steamgriddb']={'ok':True,'score':sg.get('score'),'game_id':sg.get('game_id'),'artwork':sg.get('artwork') or {}}
   except Exception as ex:r['steamgriddb']={'ok':False,'error':redact_text(ex)}
   return r

  async def catalog_store_suggestions(self,catalog_id):return await self.store_metadata.suggestions(catalog_id)

  def catalog_news(self,catalog_id,count=4,language='english'):
   e=self.catalog.get(catalog_id)
   if not e:return {'ok':False,'error':'Catalog entry not found','items':[]}
   return self.steam_news.get(int(e.get('store_appid') or 0),count,700,language)

  def seed_steam_runtime_index(self,rows):
   try:return self.store_metadata.seed_runtime_app_index(rows)
   except Exception as ex:return {'ok':False,'error':redact_text(ex),'apps':0}

  @staticmethod
  def _store_metadata_complete(e):
   en=e.get('enrichment') if isinstance(e.get('enrichment'),dict) else {};source=str(en.get('metadata_source') or '').casefold()
   if en.get('store_metadata_complete') or source=='steam':return True
   try:same_store=int(en.get('store_appid') or 0)==int(e.get('store_appid') or 0) and int(e.get('store_appid') or 0)>0
   except (TypeError,ValueError):same_store=False
   if same_store and (en.get('description') or en.get('genres') or en.get('screenshots')):return True
   external=str(en.get('match_method') or '').casefold() in {'igdb','pcgamingwiki'} or bool(en.get('external_match_method'))
   return bool(not source and not external and (en.get('description') or en.get('genres') or en.get('screenshots')))

