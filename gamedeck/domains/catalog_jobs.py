import asyncio; from ..core.i18n import tr
import hashlib
import threading
import time
from ..core.redaction import redact_text;from ..core.update_outcome import expire_copies
from .catalog_source_jobs import CatalogSourceJobMixin, persist_job_state
from . import catalog_sync_requests as requests
def _redact_job_value(value):
 if isinstance(value,dict):return {k:_redact_job_value(v) for k,v in value.items()}
 if isinstance(value,list):return [_redact_job_value(v) for v in value]
 if isinstance(value,tuple):return tuple(_redact_job_value(v) for v in value)
 if isinstance(value,str):return redact_text(value)
 return value

def _public_metadata_job(value):
 d=dict(value or {});ids=d.get('updated_ids') or [];d['updated_count']=len(ids);d['updated_ids']=list(ids[-32:]);return d
def _public_sync_job(value):
 d=dict(value or {});r=dict(d.get('result') or {});ids=list(r.get('steam_changed_ids') or []);r['steam_changed_ids']=ids[-32:];r['steam_changed_ids_truncated']=bool(r.get('steam_changed_ids_truncated')) or int(r.get('steam_changed') or 0)>len(ids) or len(ids)>32;r['steam_changed']=max(int(r.get('steam_changed') or 0),len(ids));d['result']=r or d.get('result');return d
class CatalogJobsDomain(CatalogSourceJobMixin):
  async def sync_catalog(self,progress=None):
   from ..core.catalog_sync_child import sync_in_child;result=await asyncio.to_thread(sync_in_child,self,'*',progress) or (await self.catalog.sync() if progress is None else await self.catalog.sync(progress=progress))   # in a child, else in process
   if self._maintenance_stop.is_set():raise RuntimeError(tr('Synchronisation interrompue par arrêt du Catalogue', 'Sync interrupted by the Catalog shutting down'))
   if 'updates' not in result:  # (the child looked for updates and availability itself)
    if progress:
     try:progress({'phase':'updates','current':tr('Recherche des mises à jour', 'Looking for updates')})
     except Exception:pass
    result['updates']=await asyncio.to_thread(self.catalog.updates);result['availability_hits']=await asyncio.to_thread(self.catalog_watch.refresh,self.catalog)
   settings=await asyncio.to_thread(self.settings.get)
   update_window_ok=await asyncio.to_thread(self.update_window_open)
   with self._controller_lock:playing=bool(self._active_apps)
   started=[];failed=[];skipped=[];deferred=[];await asyncio.to_thread(expire_copies,self)   # copies of automatic updates give their room back
   for u in result['updates']:
    if self._maintenance_stop.is_set():raise RuntimeError(tr('Synchronisation interrompue par arrêt du Catalogue', 'Sync interrupted by the Catalog shutting down'))
    cfg=await asyncio.to_thread(self.extras.config,u['catalog_id'])
    mode=str((cfg or {}).get('auto_update') or 'inherit')
    enabled=mode=='on' or (mode=='inherit' and bool(settings.get('auto_updates')))
    if not enabled:
     skipped.append({'catalog_id':u['catalog_id'],'reason':'policy-off'});continue
    if not update_window_ok or playing:  # Nothing starts downloading under a game in progress: the next synchronisation takes it up.
     deferred.append({'catalog_id':u['catalog_id'],'reason':'game-running' if update_window_ok else 'outside-window'});continue
    r=await self.update_catalog(u['catalog_id'],options={'automatic':True})
    if r.get('ok'):
     started.append({'catalog_id':u['catalog_id'],'result':r})
     channel=(r.get('update_channel') or {}).get('label') or 'auto'
     await asyncio.to_thread(self.logs.add,'info',f"auto update lancée: {u.get('title') or u['catalog_id']} {u.get('installed_version') or '?'} -> {r.get('to_version') or u.get('version') or '?'} canal={channel}")
    elif r.get('offered_only'):skipped.append({'catalog_id':u['catalog_id'],'reason':'adopted-form','result':r})
    elif r.get('channel_no_update'):skipped.append({'catalog_id':u['catalog_id'],'reason':'pinned-channel','result':r})
    else:failed.append({'catalog_id':u['catalog_id'],'result':r})
   if deferred:result['auto_updates_deferred']=len(deferred)
   result['auto_updates_started']=len(started);result['auto_updates_failed']=len(failed);result['auto_updates_skipped']=len(skipped)
   return result

  def _catalog_job_patch(self,kind,patch):
   attrs={'sync':'_catalog_sync_job','enrich':'_catalog_enrich_job','source':'_source_refresh_job','metadata':'_metadata_job'};attr=attrs.get(kind,'_catalog_enrich_job');patch=dict(patch or {})
   if kind=='source' and isinstance(patch.get('result'),dict) and isinstance(patch['result'].get('steam_changed_ids'),list):  # The interface reads none of them, and every one was kept, sent at each poll and saved
    result=dict(patch['result']);ids=result['steam_changed_ids'];result['steam_changed']=max(int(result.get('steam_changed') or 0),len(ids));result['steam_changed_ids_truncated']=len(ids)>32;result['steam_changed_ids']=list(ids[-32:]);patch['result']=result
   if kind=='sync' and isinstance(patch.get('result'),dict):
    result=dict(patch['result']);ids=list(result.get('steam_changed_ids') or []);self._catalog_sync_changed_ids=ids if 'steam_changed_ids' in result else list(getattr(self,'_catalog_sync_changed_ids',[]) or []);result['steam_changed_ids']=ids[-32:];result['steam_changed_ids_truncated']=len(ids)>32;patch['result']=result
   with self._catalog_job_lock:
    current=_redact_job_value(dict(getattr(self,attr)));current.update(_redact_job_value(patch));current['updated_at']=int(time.time());setattr(self,attr,current)
   try:self._persist_catalog_jobs()
   except Exception as exc:
    try:self.logs.add('error',f'catalog job state: {exc}')
    except Exception:pass
   return dict(current)

  def _persist_catalog_jobs(self):return persist_job_state(self,_redact_job_value,_public_sync_job)

  def catalog_jobs(self):
   with self._catalog_job_lock:return _redact_job_value({'ok':True,'sync':_public_sync_job(self._catalog_sync_job),'enrich':dict(self._catalog_enrich_job),'source':dict(self._source_refresh_job),'metadata':_public_metadata_job(self._metadata_job)})

  def start_catalog_sync_job(self,reason='manual'):
   with self._catalog_start_lock:return self._start_catalog_sync_job_locked(reason)

  def _start_catalog_sync_job_locked(self,reason='manual'):
   if requests.running(self):
    requests.asked_while_running(self);return {'ok':True,'started':False,'already':True,'job':self.catalog_jobs()['sync']}  # sources changed since it started: it runs once more
   recent=dict(self._catalog_sync_job or {})
   try:recent_age=time.time()-float(recent.get('started_at') or 0)
   except Exception:recent_age=999
   if recent.get('job_id') and str(recent.get('reason') or '')==str(reason or '') and recent_age<2.0 and not requests.sources_changed(self):
    return {'ok':True,'started':False,'already':True,'job':recent}
   if (self._catalog_enrich_thread and self._catalog_enrich_thread.is_alive()) or (self._metadata_thread and self._metadata_thread.is_alive()) or (self._source_refresh_thread and self._source_refresh_thread.is_alive()):
    return {'ok':False,'busy':True,'error':tr('Une autre opération Catalogue Steam est déjà en cours', 'Another Steam Catalogue operation is already in progress'),'jobs':self.catalog_jobs()}
   if reason in ('resume','auto','source-model-migration') and getattr(self,'_active_apps',None) and not self.settings.get().get('catalog_sync_while_playing'):
    self._catalog_sync_held=True;return {'ok':False,'deferred':True,'error':tr('Mise à jour du catalogue après la partie', 'Catalog update after the game')}  # taken up at rest (freshness)
   self._catalog_sync_held=False;previous=dict(self._catalog_sync_job)
   resume=str(reason or '')=='resume'
   job_id=str(previous.get('job_id') or '') if resume else hashlib.sha1(f"{time.time_ns()}:{reason}".encode()).hexdigest()[:12]
   self._catalog_job_patch('sync',{'phase':'starting','done':int(previous.get('done') or 0) if resume else 0,'total':int(previous.get('total') or 0) if resume else 0,'current':tr('Reprise', 'Resuming') if resume else tr('Préparation', 'Preparing'),'rows':int(previous.get('rows') or 0) if resume else 0,'games':0,'result':None,'error':'','reason':str(reason or 'manual'),'job_id':job_id,'resumed':resume,'started_at':int(previous.get('started_at') or time.time()) if resume else int(time.time())})
   def progress(patch):
    self._catalog_job_patch('sync',patch)
   def worker():
    try:
     # One pass, and one more each time a source was added or changed while it ran (catalog_sync_requests).
     result=requests.run_passes(self,progress,lambda result:self._catalog_job_patch('sync',{'phase':'done','current':'','result':result,'games':int(result.get('games') or result.get('count') or 0),'finished_at':int(time.time())}))
     self._catalog_sync_held=False   # it had ended before the game could stop it
     if str((self._source_refresh_job or {}).get('phase') or '')=='error':self._catalog_job_patch('source',{'phase':'superseded','current':'','error':'','result':None,'superseded_by':job_id,'finished_at':int(time.time())})
     self.logs.add('info',f"catalog sync: {result.get('games',result.get('count',0))} jeu(x)")
    except Exception as ex:
     requests.ended(self)
     if self._maintenance_stop.is_set() or getattr(self,'_catalog_sync_held',False):
      self._catalog_job_patch('sync',{'phase':'interrupted','current':'','error':'','finished_at':int(time.time())})
     else:
      self._catalog_job_patch('sync',{'phase':'error','current':'','error':str(ex),'finished_at':int(time.time())})
      self.logs.add('error',f'catalog sync: {ex}')
   requests.began(self);self._catalog_sync_thread=threading.Thread(target=worker,daemon=True,name='gamedeck-catalog-sync')
   self._catalog_sync_thread.start()
   return {'ok':True,'started':True,'job':self.catalog_jobs()['sync']}

  def run_catalog_sync_job(self,timeout=3600):
   r=self.start_catalog_sync_job('rpc')
   if not r.get('ok'):return r
   t=self._catalog_sync_thread
   if t:t.join(timeout)
   job=self.catalog_jobs()['sync']
   if job.get('phase')=='done':return job.get('result') or {'ok':True}
   return {'ok':False,'error':job.get('error') or 'Synchronisation toujours en cours','job':job}

  def catalog_sync_job_status(self):
   return self.catalog_jobs()['sync']

  async def refresh_source(self,provider_id):
   return await self.catalog.sync_provider(provider_id)
