"""Large Steam metadata matching worker extracted from the Decky domain facade.

Keeping it here makes metadata.py reviewable while preserving the exact runtime
contract and state owned by GameDeckApp.
"""
import asyncio
import threading
import time
from .metadata_match_batch import MetadataMatchBatch
from .metadata_match_secondary import enrich_secondary
from ..core.redaction import redact_text
from ..core.metadata_identity import metadata_identity_report
from ..core.i18n import tr


def start_catalog_auto_match_locked(self,limit=0,force=False):
 if self._metadata_thread and self._metadata_thread.is_alive():
  return {'ok':False,'error':tr('Association Steam déjà en cours', 'Steam matching already in progress'),'job':self.catalog_jobs()['metadata']}
 if (self._catalog_sync_thread and self._catalog_sync_thread.is_alive()) or (self._catalog_enrich_thread and self._catalog_enrich_thread.is_alive()):
  return {'ok':False,'busy':True,'error':tr('Une autre opération Catalogue Steam est déjà en cours', 'Another Steam Catalogue operation is already in progress'),'jobs':self.catalog_jobs()}
 try:limit=max(0,min(100000,int(limit or 0)))
 except (TypeError,ValueError):limit=0
 previous=dict(getattr(self,'_metadata_job',{}) or {})
 resume=(str(previous.get('phase') or '')=='interrupted' and not force)
 resume_offset=int(previous.get('overall_done') or previous.get('done') or 0) if resume else 0
 previous_total=int(previous.get('overall_total') or previous.get('total') or 0) if resume else 0
 started_at=int(previous.get('started_at') or time.time()) if resume else int(time.time())
 self._metadata_job={'phase':'starting','total':0,'done':0,'overall_total':previous_total,'overall_done':resume_offset,'resume_offset':resume_offset,'resumed':resume,'matched':int(previous.get('matched') or 0) if resume else 0,'local_matched':int(previous.get('local_matched') or 0) if resume else 0,'network_matched':int(previous.get('network_matched') or 0) if resume else 0,'network_total':0,'network_done':0,'network_started_at':0,'fast_local_total':0,'fast_local_done':0,'fast_ready':False,'secondary_workers':0,'sgdb_only':int(previous.get('sgdb_only') or 0) if resume else 0,'external':int(previous.get('external') or 0) if resume else 0,'external_igdb':int(previous.get('external_igdb') or 0) if resume else 0,'external_pcgw':int(previous.get('external_pcgw') or 0) if resume else 0,'artwork':int(previous.get('artwork') or 0) if resume else 0,'artwork_missing':int(previous.get('artwork_missing') or 0) if resume else 0,'review':int(previous.get('review') or 0) if resume else 0,'failed':int(previous.get('failed') or 0) if resume else 0,'rate_limited':int(previous.get('rate_limited') or 0) if resume else 0,'failure_reasons':dict(previous.get('failure_reasons') or {}) if resume else {},'current':tr('Reprise du scan Steam', 'Resuming the Steam scan') if resume else tr('Lecture du catalogue', 'Reading the catalogue'),'sgdb':False,'app_index':{},'updated_ids':list(previous.get('updated_ids') or []) if resume else [],'recent_failures':list(previous.get('recent_failures') or [])[-12:] if resume else [],'retry_after':0,'limit':limit,'error':'','started_at':started_at}
 self._metadata_cancel.clear()
 if hasattr(self,'_metadata_shutdown'):self._metadata_shutdown.clear()
 try:self._persist_catalog_jobs()
 except Exception:pass
 def nap(seconds):
  return self._metadata_cancel.wait(max(0,seconds))
 def worker():
  persistent_limit=False;store_blocked=False;pending={}
  batch=MetadataMatchBatch(self)
  mark=batch.mark;bump=batch.bump;remember=batch.remember;flush=batch.flush;maybe_flush=batch.maybe_flush
  try:
   unmatched=lambda e:e if not e.get('identity_unreliable') and (not e.get('store_appid') or not e.get('enrichment')) else None
   picked=getattr(self.catalog,'picked',None);rows=picked(unmatched,False) if callable(picked) else [e for e in self.catalog.list(False) if unmatched(e)]
   sgdb=bool(self.steamgriddb.status().get('configured')) and self.settings.get().get('steamgriddb_enabled') is not False
   ext_on=bool(getattr(self,'external_meta',None) and self.external_meta.enabled())
   ext_mode=self.external_meta.scan_mode() if ext_on and hasattr(self.external_meta,'scan_mode') else (self.external_meta.mode() if ext_on else 'off')
   if ext_on and self.external_meta.igdb_configured():
    probe=self.external_meta.probe();self._metadata_job['external_status']=probe
    if not probe.get('ok'):
     self.logs.add('warning',f"IGDB indisponible pour ce scan: {redact_text(probe.get('error') or 'test échoué')} · repli PCGamingWiki")
   memory=self._load_scan_memory();now_s=int(time.time());skipped=0
   if not force and memory:
    keep=[]
    for e in rows:
     m=memory.get(str(e.get('id')))
     has_art=any(dict(e.get('artwork') or {}).get(k) for k in ('cover','header','hero'))
     ttl=self.SCAN_MEMORY_TTL if has_art else self.ARTWORK_RETRY_TTL
     recent=(not e.get('store_appid') and isinstance(m,dict) and m.get('fp')==self._scan_fingerprint(e) and now_s-int(m.get('t') or 0)<ttl)
     same_sgdb=(not sgdb) or bool(m.get('sgdb'))
     same_ext=(not ext_on) or (isinstance(m,dict) and m.get('ext')==ext_mode)
     if recent and same_sgdb and same_ext:
      skipped+=1;continue
     keep.append(e)
    rows=keep
   self._metadata_job['skipped_recent']=skipped
   if limit>0:rows=rows[:limit]
   overall_total=max(int(self._metadata_job.get('overall_total') or 0),int(self._metadata_job.get('resume_offset') or 0)+len(rows))
   self._metadata_job.update({'phase':'running','total':len(rows),'overall_total':overall_total,'fast_local_total':len(rows),'current':tr('Préparation de l’index Steam', 'Preparing the Steam index'),'sgdb':sgdb})
   try:self._persist_catalog_jobs()
   except Exception:pass
   try:self.logs.add('info',f"Steam metadata scan {'resume' if resume else 'start'}: candidates={len(rows)} skipped_recent={skipped} overall={self._metadata_job.get('overall_done',0)}/{overall_total} force={bool(force)}")
   except Exception:pass
   if not rows:
    self._metadata_job.update({'phase':'done','current':'','app_index':{'available':False,'source':'not-needed','apps':0,'keys':0,'error':''},'finished_at':int(time.time())})
    return
   idx_box={};idx_done=threading.Event()
   def warm_index():
    try:idx_box['value']=self.store_metadata.warm_app_index(cancel_event=self._metadata_cancel)
    except Exception as ex:idx_box['value']={'available':False,'error':redact_text(ex)}
    finally:idx_done.set()
   threading.Thread(target=warm_index,daemon=True,name='gamedeck-steam-app-index').start()
   while not idx_done.wait(.10):
    if self._metadata_cancel.is_set():
     self._metadata_job.update({'phase':'interrupted' if getattr(self,'_metadata_shutdown',None) and self._metadata_shutdown.is_set() else 'cancelled','current':'','finished_at':int(time.time())});
     try:self._persist_catalog_jobs()
     except Exception:pass
     return
   self._metadata_job['app_index']=idx_box.get('value') or {'available':False,'error':tr('Index Steam indisponible', 'Steam index unavailable')}
   remaining=[]
   for e in rows:
    if self._metadata_cancel.is_set():break
    self._metadata_job['current']=e.get('title') or e.get('id')
    r=None
    if e.get('store_appid'):
     aid=int(e['store_appid']);minimal={'name':e.get('title') or '', 'match_method':'existing_appid','match_score':1.0,'matched_name':e.get('title') or ''}
     r={'ok':True,'matched':True,'store_appid':aid,'metadata':minimal,'artwork':self.store_metadata.cdn_artwork(aid),'hydrated':False,'local_index':True}
    else:
     try:
      hit=self.store_metadata.local_exact(e)
      if hit:
       match={'name':hit['name'],'match_method':'app_list_exact','match_score':hit['score'],'match_query':hit['query'],'matched_name':hit['name']}
       r={'ok':True,'matched':True,'store_appid':hit['app_id'],'metadata':match,'artwork':self.store_metadata.cdn_artwork(hit['app_id']),'hydrated':False,'local_index':True}
     except Exception as ex:self.logs.add('warning',f'Steam local exact {e.get("title")}: {redact_text(ex)}')
    if r and r.get('matched'):
     remember(e['id'],{'store_appid':r['store_appid'],'metadata':r['metadata'],'artwork':r['artwork']});bump('matched');bump('local_matched')
     try:
      ident=metadata_identity_report(e);m=dict(r.get('metadata') or {});a=dict(r.get('artwork') or {})
      self.logs.add('info',f"[metadata:bind] id={e.get('id')!r} title={ident['original_title']!r} normalized={ident['normalized_title']!r} aliases={ident['aliases']!r} reason=local_exact matched={m.get('matched_name')!r} score={float(m.get('match_score') or 0):.3f} appid={r.get('store_appid') or 0} artwork={sorted(k for k,v in a.items() if v)!r}")
     except Exception:pass
     mark(e['id'])
    else:remaining.append(e)
    bump('done');bump('fast_local_done')
    maybe_flush()
    if (int(self._metadata_job.get('fast_local_done') or 0)&31)==0:time.sleep(.004)
   flush()
   self._metadata_job.update({'fast_ready':True,'fast_ready_at':int(time.time()),'current':tr('Association locale prête · enrichissement réseau en arrière-plan', 'Local matching ready · network enrichment in the background')})
   self._metadata_job['done']=max(0,int(self._metadata_job.get('local_matched') or 0)-(int(previous.get('local_matched') or 0) if resume else 0));self._metadata_job['overall_done']=min(int(self._metadata_job.get('overall_total') or 0),int(self._metadata_job.get('resume_offset') or 0)+int(self._metadata_job.get('done') or 0));self._metadata_job.update({'current':tr('Recherche Store des cas ambigus', 'Store search for the ambiguous cases'),'network_total':len(remaining),'network_done':0,'network_started_at':int(time.time())})
   import queue as _queue
   q=_queue.Queue(maxsize=1024);DONE=object()
   def queue_put(item,cancel_sensitive=True):
    while True:
     if cancel_sensitive and self._metadata_cancel.is_set():return False
     try:q.put(item,timeout=.10);return True
     except _queue.Full:
      try:
       if workers and not any(x.is_alive() for x in workers):return False
      except UnboundLocalError:
       continue
   def finish(e,r,patch):
    if patch:remember(e['id'],patch);mark(e['id'])
    try:
     ident=metadata_identity_report(e);meta=dict((patch or {}).get('metadata') or r.get('metadata') or {});art=dict((patch or {}).get('artwork') or r.get('artwork') or {})
     reason='matched' if r.get('matched') else ('needs_review' if r.get('needs_review') else ('rate_limited' if r.get('rate_limited') else ('fallback_applied' if patch else 'no_match')))
     self.logs.add('info',f"[metadata:bind] id={e.get('id')!r} title={ident['original_title']!r} normalized={ident['normalized_title']!r} aliases={ident['aliases']!r} reason={reason} matched={meta.get('matched_name')!r} score={float(meta.get('match_score') or 0):.3f} appid={(patch or {}).get('store_appid') or r.get('store_appid') or 0} artwork={sorted(k for k,v in art.items() if v)!r}")
    except Exception:pass
    if not r.get('rate_limited') and not self._metadata_cancel.is_set():
     batch.remember_scan(e,matched=r.get('matched'),sgdb=sgdb,ext_mode=ext_mode)
    art_now={**dict(e.get('artwork') or {}),**dict((patch or {}).get('artwork') or {})}
    if not any(art_now.get(k) for k in ('cover','header','hero')):bump('artwork_missing')
    if not r.get('matched'):
     reason='low_score' if r.get('needs_review') else ('rate_limited' if r.get('rate_limited') else ('provider_fallback' if patch else ('provider_error' if r.get('error') and r.get('error')!='No result' else 'no_candidates')))
     with batch.mu:
      reasons=self._metadata_job.setdefault('failure_reasons',{});reasons[reason]=int(reasons.get(reason) or 0)+1
     if r.get('needs_review'):bump('review')
     elif not patch:bump('failed')
     if not patch:
      with batch.mu:
       if len(self._metadata_job['recent_failures'])<12:self._metadata_job['recent_failures'].append({'id':e.get('id'),'title':e.get('title'),'reason':reason,'error':r.get('error') or (tr('Correspondance ambiguë', 'Ambiguous match') if r.get('needs_review') else tr('Aucune correspondance fiable', 'No reliable match'))})
    bump('done');bump('network_done');maybe_flush()
   def secondary_worker():
    while True:
     item=q.get()
     try:
      if item is DONE:return
      if self._metadata_cancel.is_set():continue
      e,r,patch=item
      enrich_secondary(self,e,r,patch,sgdb=sgdb,external_enabled=ext_on,store_blocked=store_blocked,bump=bump,bulk_fast=True,force_refresh=force)
      finish(e,r,patch)
     finally:
      q.task_done()
   worker_count=3 if (sgdb and ext_on) else (2 if (sgdb or ext_on) else 0)
   self._metadata_job['secondary_workers']=worker_count
   workers=[threading.Thread(target=secondary_worker,daemon=True,name=f'gamedeck-metadata-fallback-{i+1}') for i in range(worker_count)]
   for t in workers:t.start()
   loop=asyncio.new_event_loop()
   try:
    for e in remaining:
     if self._metadata_cancel.is_set():break
     self._metadata_job['current']=e.get('title') or e.get('id');r={'ok':False,'error':'No result'}
     try:
      ident=metadata_identity_report(e);self.logs.add('info',f"[metadata:search] id={e.get('id')!r} title={ident['original_title']!r} normalized={ident['normalized_title']!r} aliases={ident['aliases']!r}")
     except Exception:pass
     if not store_blocked:
      for attempt in range(3):
       try:
        try:r=loop.run_until_complete(self.store_metadata.auto_match(e['id'],hydrate=False,persist=False,entry=e,use_local_index=False,bulk_fast=True))
        except TypeError as compat_ex:
         if 'unexpected keyword' not in str(compat_ex):raise
         r=loop.run_until_complete(self.store_metadata.auto_match(e['id'],hydrate=False))
       except Exception as ex:r={'ok':False,'error':redact_text(ex)}
       if not r.get('rate_limited'):break
       retry=max(5,min(300,int(r.get('retry_after') or 45)));self._metadata_job['phase']='rate_limited';self._metadata_job['retry_after']=retry;bump('rate_limited')
       if attempt==2:persistent_limit=True;store_blocked=True;self._metadata_job['phase']='rate_limit_stop';break
       if nap(retry+1):break
       self._metadata_job['phase']='running'
     else:r={'ok':False,'rate_limited':True,'retry_after':self._metadata_job.get('retry_after') or 45,'error':tr('Recherche dans le Magasin Steam différée : trop de demandes refusées', 'Steam Store search postponed: too many requests refused')}
     if self._metadata_cancel.is_set():break
     if store_blocked and not (sgdb or ext_on):break
     if not store_blocked:self._metadata_job['phase']='running';self._metadata_job['retry_after']=0
     patch={}
     if r.get('matched'):
      patch={'store_appid':r['store_appid'],'metadata':r['metadata'],'artwork':r['artwork']};bump('matched');bump('network_matched')
     if (sgdb or ext_on) and not r.get('matched'):
      if not queue_put((e,r,patch)):break  # cancellation/full-queue safe
     else:
      finish(e,r,patch)
   finally:
    loop.close()
    for _ in workers:queue_put(DONE,cancel_sensitive=False)
    while any(t.is_alive() for t in workers):
     for t in workers:t.join(0.1)
   flush()
  except Exception as ex:
   try:flush()
   except Exception:pass
   self._metadata_job.update({'phase':'error','current':'','error':redact_text(ex),'finished_at':int(time.time())})
   try:self._persist_catalog_jobs()
   except Exception:pass
   self.logs.add('error',f'catalog auto-match: {redact_text(ex)}')
   return
  self._metadata_job['current']='';self._metadata_job['finished_at']=int(time.time())
  if self._metadata_cancel.is_set():self._metadata_job['phase']='interrupted' if getattr(self,'_metadata_shutdown',None) and self._metadata_shutdown.is_set() else 'cancelled'
  elif persistent_limit:self._metadata_job['phase']='rate_limit_stop'
  else:self._metadata_job['phase']='done'
  try:self._persist_catalog_jobs()
  except Exception:pass
  try:getattr(self.logs,'flush_verbose',lambda:None)();self.logs.add('info',f"Steam metadata scan {self._metadata_job.get('phase')}: overall={self._metadata_job.get('overall_done',self._metadata_job.get('done',0))}/{self._metadata_job.get('overall_total',self._metadata_job.get('total',0))} matched={self._metadata_job.get('matched',0)} failed={self._metadata_job.get('failed',0)} review={self._metadata_job.get('review',0)}")
  except Exception:pass
 self._metadata_thread=threading.Thread(target=worker,daemon=True,name='gamedeck-steam-metadata')
 self._metadata_thread.start()
 return {'ok':True,'started':True,'job':(self.catalog_jobs()['metadata'] if hasattr(self,'catalog_jobs') else dict(self._metadata_job))}
