from ..core.i18n import tr
class CatalogPopulationDomain:
  def start_steam_catalog_population(self,artwork=True,resume_hint=None):
   return self.steam_catalog_population.start(bool(artwork),resume_hint)

  def steam_catalog_population_status(self):return self.steam_catalog_population.status()

  def claim_steam_catalog_population_batch(self,client_id,limit=8):
   if self._catalog_sync_thread and self._catalog_sync_thread.is_alive():
    return {'ok':True,'waiting':'catalog-sync','rows':[],'job':self.steam_catalog_population.status()}
   claim=self.steam_catalog_population.claim(client_id,limit);ids=list(claim.pop('ids',[]) or [])
   if not ids:return claim
   rows=self.catalog.steam_projection(ids);missing=max(0,len(ids)-len(rows));claim['rows']=rows;claim['missing']=missing
   # A catalogue sync can remove every row from an already-snapshotted lease. An old
   # frontend would otherwise keep reclaiming that empty lot forever because it has
   # nothing to send to Steam and therefore never commits. Advance it backend-side.
   if not rows and missing and claim.get('lease_id'):
    committed=self.steam_catalog_population.commit(client_id,claim.get('lease_id'),{'failed':missing})
    if committed.get('ok'):
     claim.pop('lease_id',None);claim['advanced_missing']=missing;claim['job']=committed.get('job')
    else:claim.update({'ok':False,'error':committed.get('error') or tr('Lot Steam introuvable', 'Steam batch not found'),'job':committed.get('job') or claim.get('job')})
   return claim

  def commit_steam_catalog_population_batch(self,client_id,lease_id,stats=None):
   return self.steam_catalog_population.commit(client_id,lease_id,stats)

  def cancel_steam_catalog_population(self):return self.steam_catalog_population.cancel()

  def release_steam_catalog_population_lease(self,client_id):return self.steam_catalog_population.release(client_id)
