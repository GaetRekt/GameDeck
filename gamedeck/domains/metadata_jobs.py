import asyncio
import hashlib
import json
import threading
import time
from ..services.metadata_match import start_catalog_auto_match_locked
from ..core.atomic_io import atomic_read_text, atomic_write_chunks, json_chunks
from ..core.i18n import tr


class MetadataJobsMixin:
  def start_catalog_enrich_job(self,limit=100):
   with self._catalog_start_lock:
    return self._start_catalog_enrich_job_locked(limit)

  def _start_catalog_enrich_job_locked(self,limit=100):
   if self._catalog_enrich_thread and self._catalog_enrich_thread.is_alive():
    return {'ok':True,'started':False,'already':True,'job':self.catalog_jobs()['enrich']}
   if (self._catalog_sync_thread and self._catalog_sync_thread.is_alive()) or (self._metadata_thread and self._metadata_thread.is_alive()):
    return {'ok':False,'busy':True,'error':tr('Une autre opération Catalogue Steam est déjà en cours', 'Another Steam Catalogue operation is already in progress'),'jobs':self.catalog_jobs()}
   try:limit=max(1,min(1000,int(limit or 100)))
   except (TypeError,ValueError):limit=100
   self._catalog_job_patch('enrich',{'phase':'starting','done':0,'total':0,'current':tr('Préparation', 'Preparing'),'enriched':0,'failed':0,'skipped':0,'result':None,'error':'','limit':limit,'started_at':int(time.time())})
   def progress(patch):self._catalog_job_patch('enrich',patch)
   def worker():
    try:
     if self._maintenance_stop.is_set():raise RuntimeError(tr('Enrichissement interrompu par arrêt du Catalogue', 'Enrichment interrupted by the Catalog shutting down'))
     self._catalog_job_patch('enrich',{'phase':'running','current':tr('Métadonnées Steam', 'Steam metadata')})
     result=asyncio.run(self.enrich_catalog_all(limit,progress=progress))
     if result.get('interrupted') or self._maintenance_stop.is_set():
      self._catalog_job_patch('enrich',{'phase':'interrupted','current':'','error':'','result':result,'finished_at':int(time.time())})
      return
     self._catalog_job_patch('enrich',{'phase':'done','current':'','result':result,'enriched':int(result.get('enriched') or 0),'failed':int(result.get('failed') or 0),'skipped':int(result.get('skipped') or 0),'finished_at':int(time.time())})
    except Exception as ex:
     if self._maintenance_stop.is_set():
      self._catalog_job_patch('enrich',{'phase':'interrupted','current':'','error':'','finished_at':int(time.time())})
     else:
      self._catalog_job_patch('enrich',{'phase':'error','current':'','error':str(ex),'finished_at':int(time.time())})
      self.logs.add('error',f'catalog enrich: {ex}')
   self._catalog_enrich_thread=threading.Thread(target=worker,daemon=True,name='gamedeck-catalog-enrich')
   self._catalog_enrich_thread.start()
   return {'ok':True,'started':True,'job':self.catalog_jobs()['enrich']}

  def run_catalog_enrich_job(self,limit=100,timeout=3600):
   r=self.start_catalog_enrich_job(limit)
   if not r.get('ok'):return r
   t=self._catalog_enrich_thread
   if t:t.join(timeout)
   job=self.catalog_jobs()['enrich']
   if job.get('phase')=='done':return job.get('result') or {'ok':True}
   return {'ok':False,'error':job.get('error') or 'Enrichissement toujours en cours','job':job}

  def catalog_auto_match_status(self):return self.catalog_jobs()['metadata']

  def catalog_metadata_updates(self,offset=0,limit=512,kind='metadata'):
   ids=list((getattr(self,'_catalog_sync_changed_ids',[]) if str(kind or '')=='sync' else self._metadata_job.get('updated_ids')) or []);offset=max(0,int(offset or 0));limit=max(1,min(1024,int(limit or 512)));part=ids[offset:offset+limit]
   return {'ok':True,'kind':'sync' if str(kind or '')=='sync' else 'metadata','count':len(ids),'offset':offset,'ids':part,'next_offset':offset+len(part) if offset+len(part)<len(ids) else None}

  def _scan_memory_path(self):return self.catalog.store.path.with_name('steam-match-scan.json')

  def _load_scan_memory(self):
   try:
    d=json.loads(atomic_read_text(self._scan_memory_path(),encoding='utf-8',max_bytes=32*1024*1024))
    return d if isinstance(d,dict) else {}
   except (OSError,ValueError):return {}

  def _save_scan_memory(self,mem):
   try:atomic_write_chunks(self._scan_memory_path(),json_chunks(mem,separators=(',',':')),0o600)
   except OSError as ex:self.logs.add('warning',f'mémoire d’association non enregistrée : {ex}')

  @staticmethod
  def _scan_fingerprint(e):
   return hashlib.sha1('\x1f'.join([str(e.get('title') or '')]+sorted(str(x.get('title') or '') for x in (e.get('sources') or []))).encode('utf-8','replace')).hexdigest()[:16]

  def start_catalog_auto_match(self,limit=0,force=False):
   with self._catalog_start_lock:return self._start_catalog_auto_match_locked(limit,force)

  def _start_catalog_auto_match_locked(self,limit=0,force=False):
   return start_catalog_auto_match_locked(self,limit,force)

  def cancel_catalog_auto_match(self):
   if not (self._metadata_thread and self._metadata_thread.is_alive()):return {'ok':True,'already':True,'job':self.catalog_jobs()['metadata']}
   self._metadata_cancel.set()
   return {'ok':True,'job':self.catalog_jobs()['metadata']}
