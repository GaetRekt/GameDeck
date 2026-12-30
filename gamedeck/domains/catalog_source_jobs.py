import asyncio
import hashlib
import threading
import time

from ..core.redaction import redact_text
from ..core.i18n import tr

_JOB_SAVE_LOCK = threading.Lock()


def persist_job_state(app, redact, public_sync=dict):
  """Persist catalog job state without holding ``_catalog_job_lock`` during I/O.

  * The snapshot is taken under the job lock, redaction and the write happen after.
  * ``metadata.updated_ids`` and the private ``steam_delta`` are internal catalogue ids
    only: redacting each of them (≈175 ms for 30k ids) ran at every metadata flush and
    blocked the 1 s job poll.
  * A sequence number stops a slower writer from replacing a newer snapshot on disk
    (the state is persisted after the lock is released).
  """
  with app._catalog_job_lock:
    seq = app._job_state_seq = getattr(app, '_job_state_seq', 0) + 1
    snap = {'sync': public_sync(app._catalog_sync_job), 'enrich': dict(app._catalog_enrich_job),
            'source': dict(app._source_refresh_job), 'metadata': dict(getattr(app, '_metadata_job', {}) or {})}
    ids = list(snap['metadata'].pop('updated_ids', None) or [])
    delta = list(getattr(app, '_catalog_sync_changed_ids', []) or [])
  payload = redact(snap)
  payload['metadata']['updated_ids'] = [str(x)[:256] for x in ids]
  payload['steam_delta'] = [str(x)[:256] for x in delta]
  with _JOB_SAVE_LOCK:
    if seq < getattr(app, '_job_state_saved', 0):return payload
    app._catalog_job_store.save(payload);app._job_state_saved = seq
  return payload


class CatalogSourceJobMixin:
  def start_source_refresh_job(self,provider_id):
   pid=str(provider_id or '').strip()
   if not pid:return {'ok':False,'error':tr('Source manquante', 'Source missing')}
   if not pid.isprintable() or pid!=pid.encode('utf-8','replace').decode('utf-8'):return {'ok':False,'error':tr('Source introuvable', 'Source not found')}   # No source id carries a lone surrogate or a control character
   with self._catalog_start_lock:
    if self._source_refresh_thread and self._source_refresh_thread.is_alive():
     current=dict(self._source_refresh_job)
     if str(current.get('provider') or '')==pid:return {'ok':True,'started':False,'already':True,'job':current}
     return {'ok':False,'busy':True,'error':tr(f"Rafraîchissement de {current.get('provider') or 'source'} déjà en cours", f"Refresh of {current.get('provider') or 'source'} already in progress"),'job':current}
    if (self._catalog_sync_thread and self._catalog_sync_thread.is_alive()) or (self._catalog_enrich_thread and self._catalog_enrich_thread.is_alive()) or (self._metadata_thread and self._metadata_thread.is_alive()):
     return {'ok':False,'busy':True,'error':tr('Une opération Catalogue Steam est déjà en cours', 'A Steam Catalogue operation is already in progress'),'jobs':self.catalog_jobs()}
    job_id=hashlib.sha1(f"source:{pid}:{time.time_ns()}".encode()).hexdigest()[:12]
    self._catalog_job_patch('source',{'phase':'starting','provider':pid,'current':tr('Préparation', 'Preparing'),'provider_phase':'starting','bytes_done':0,'bytes_total':0,'items_done':0,'items_total':0,'rows':0,'games':0,'result':None,'error':'','job_id':job_id,'started_at':int(time.time()),'finished_at':0})
    def progress(patch):self._catalog_job_patch('source',patch)
    def worker():
     try:
      from ..core.catalog_sync_child import sync_in_child;result=sync_in_child(self,pid,progress)   # synchronised in a child process: the merge's memory is given back when it ends
      if result is None:result=asyncio.run(self.catalog.sync_provider(pid,progress=progress))
      if result.get('ok') is False:
       self._catalog_job_patch('source',{'phase':'error','current':'','error':str(result.get('error') or tr('Échec', 'Failed')),'result':result,'finished_at':int(time.time())})
      else:
       self._catalog_job_patch('source',{'phase':'done','current':'','provider_phase':'done','result':result,'rows':int(result.get('provider_count') or 0),'games':int(result.get('games') or result.get('count') or 0),'finished_at':int(time.time())})
     except Exception as ex:
      self._catalog_job_patch('source',{'phase':'error','current':'','error':redact_text(ex),'finished_at':int(time.time())})
      try:self.logs.add('error',f'source refresh {pid}: {redact_text(ex)}')
      except Exception:pass
    self._source_refresh_thread=threading.Thread(target=worker,daemon=True,name=f'gamedeck-source-refresh-{pid[:24]}')
    self._source_refresh_thread.start()
    return {'ok':True,'started':True,'job':dict(self._source_refresh_job)}

  def source_refresh_job_status(self):
   with self._catalog_job_lock:return dict(self._source_refresh_job)

