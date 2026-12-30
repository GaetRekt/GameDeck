import asyncio
from ..core.catalog import normalize_title
from ..core.catalog_common import catalog_search_title, release_matches_game, release_set_aside
from ..core.redaction import redact_text
from .catalog_live_releases import live_release_rows
from ..providers.gamesourcehub_download_http import StoreDownloadError
from ..core.gsh_api_diagnostics import operation
class CatalogSearchDomain:
  async def search(self,q,provider_timeout=None,global_timeout=None,exclude_providers=()):
   # Interactive provider search is intentionally different from catalog sync: an
   # empty query would ask manifest/Hydra providers for their entire catalog and can
   # easily create thousands of QAM rows. Catalog sync calls providers directly, so
   # refusing an empty *interactive* query is safe and keeps the controller UI snappy.
   query=str(q or '').strip()
   if not query:return []
   enabled=[(str(pid),p) for pid,p in self.providers.providers.items() if getattr(p,'enabled',True) and str(pid) not in exclude_providers]
   if not enabled:return []
   # Providers are independent and most remote implementations already offload their
   # blocking I/O with asyncio.to_thread(). Searching them sequentially meant one slow
   # remote source delayed every healthy/local source. Keep concurrency modest so a
   # large source list cannot create a connection storm.
   sem=asyncio.Semaphore(max(1,int(getattr(self,'SEARCH_CONCURRENCY',4) or 4)))
   async def one(pid,provider):
    pid=str(pid or getattr(provider,'id','?') or '?')
    try:
     async with sem:
      timeout=max(0.05,float(provider_timeout if provider_timeout is not None else (getattr(self,'SEARCH_PROVIDER_TIMEOUT',25.0) or 25.0)))
      rows=await asyncio.wait_for(provider.search(query),timeout=timeout)
     if not isinstance(rows,list):return []
     clean=[]
     for row in rows:
      if not isinstance(row,dict):continue
      item=dict(row);item['provider']=pid
      # A row without an installable identity cannot be opened safely by get_variants.
      if not str(item.get('id') or '').strip() or not str(item.get('title') or '').strip():continue
      clean.append(item)
     return clean
    except asyncio.TimeoutError:
     await asyncio.to_thread(self.logs.add,'warning',f'provider {pid}: recherche expirée')
     return []
    except Exception as e:
     await asyncio.to_thread(self.logs.add,'error',f'provider {pid}: {redact_text(e)}')
     return []
   tasks=[asyncio.create_task(one(pid,p)) for pid,p in enabled]
   global_timeout=max(0.1,float(global_timeout if global_timeout is not None else (getattr(self,'SEARCH_GLOBAL_TIMEOUT',35.0) or 35.0)))
   done,pending=await asyncio.wait(tasks,timeout=global_timeout)
   if pending:
    for task in pending:task.cancel()
    await asyncio.to_thread(self.logs.add,'warning',f'recherche providers: {len(pending)} source(s) annulée(s) après délai global')
    await asyncio.gather(*pending,return_exceptions=True)
   groups=[]
   for task in tasks:
    if task in done and not task.cancelled():
     try:groups.append(task.result())
     except Exception:groups.append([])
    else:groups.append([])
   # Stable, backend-side de-duplication means every frontend (QAM, future native
   # bridge, tests) gets the same contract. Provider + id is the canonical identity;
   # keep the first row to preserve provider order and deterministic rendering.
   out=[];seen=set()
   for rows in groups:
    for row in rows:
     key=(str(row.get('provider') or ''),str(row.get('id') or ''))
     if key in seen:continue
     seen.add(key);out.append(row)
   return out
  def _release_matches_entry(self,entry,row):return release_matches_game(entry,row)
  @staticmethod
  def _copy_release_choice_result(result):
   if not isinstance(result,dict):return result
   out=dict(result)
   if isinstance(out.get('items'),list):out['items']=[dict(x) if isinstance(x,dict) else x for x in out['items']]
   if isinstance(out.get('provider_counts'),dict):out['provider_counts']=dict(out['provider_counts'])
   return out

  def _cached_release_choice(self,catalog_id,provider,source_id,grace=180.0):
   """Return an exact backend-produced release without another provider sweep.

   The normal chooser cache is intentionally fresh for display (20 s), but a controller
   selection is a short transaction: after the user picked one exact provider/id we may
   safely reuse that already-produced row for a few minutes.  This prevents the final
   click from restarting a slow GameSourceHub search while still refusing any id that
   was never emitted by the backend.
   """
   key=str(catalog_id or '');cache=getattr(self,'_release_choices_cache',None)
   if not isinstance(cache,dict):return None
   hit=cache.get(key)
   if not isinstance(hit,tuple) or len(hit)!=2:return None
   try:remaining=float(hit[0] or 0)-asyncio.get_running_loop().time()
   except RuntimeError:return None
   if remaining < -(max(20.0,float(grace))-20.0):return None
   result=hit[1] if isinstance(hit[1],dict) else {}
   for row in result.get('items') or []:
    if not isinstance(row,dict):continue
    if str(row.get('provider') or '')==str(provider or '') and str(row.get('id') or '')==str(source_id or ''):return dict(row)
   return None
  @operation
  async def catalog_release_choices(self,catalog_id):
   """Live releases: 20 s display freshness, 3 min selection grace, shared inflight."""
   key=str(catalog_id or '')
   loop=asyncio.get_running_loop();now=loop.time()
   cache=getattr(self,'_release_choices_cache',None)
   if not isinstance(cache,dict):cache={};self._release_choices_cache=cache
   hit=cache.get(key)
   if isinstance(hit,tuple) and len(hit)==2 and float(hit[0] or 0)>now:
    result=self._copy_release_choice_result(hit[1]);result['cached']=True;return result
   inflight=getattr(self,'_release_choices_inflight',None)
   if not isinstance(inflight,dict):inflight={};self._release_choices_inflight=inflight
   task=inflight.get(key)
   if task is None or task.done():
    task=asyncio.create_task(self._compute_catalog_release_choices(catalog_id))
    inflight[key]=task
    def cleanup(done,key=key):
     current=getattr(self,'_release_choices_inflight',{}).get(key)
     if current is done:getattr(self,'_release_choices_inflight',{}).pop(key,None)
    task.add_done_callback(cleanup)
   result=await asyncio.shield(task)
   if isinstance(result,dict) and result.get('ok'):
    now=loop.time();retention_cutoff=now-160.0
    for old_key,old in sorted(list(cache.items()),key=lambda kv:float(kv[1][0] or 0) if isinstance(kv[1],tuple) and kv[1] else 0.0):
     if not isinstance(old,tuple) or len(old)!=2 or float(old[0] or 0)<=retention_cutoff or len(cache)>=64:cache.pop(old_key,None)
    cache[key]=(now+(0 if result.get('fresh_release_list') else 20.0),self._copy_release_choice_result(result))
   return self._copy_release_choice_result(result)

  async def _compute_catalog_release_choices(self,catalog_id):
   entry=await asyncio.to_thread(self.catalog.get,catalog_id)
   if not entry:return {'ok':False,'error':'Catalog entry not found','items':[]}
   query=catalog_search_title(entry)
   stored=[dict(s) for s in (entry.get('sources') or []) if isinstance(s,dict) and self._release_matches_entry(entry,s)]
   live=[];authoritative=set()
   if query:
    try:
     # Release refresh is an interactive background enhancement, not a full source
     # sync. Slow providers keep their persisted rows instead of holding the chooser.
     live,authoritative=await live_release_rows(self,entry,stored,query)
    except StoreDownloadError as e:
     return {'ok':False,'error':str(e),'code':e.code,'items':[],'retryable':e.retryable,'refreshRequired':e.refresh_required,'retry_after_ms':e.retry_after*1000}
    except Exception as e:
     await asyncio.to_thread(self.logs.add,'warning',f'release choices {catalog_id}: {redact_text(e)}');live=[]
   # Exact live rows supersede that provider's persisted catalogue snapshot. Keeping both would
   # resurrect releases that disappeared upstream and makes a just-refreshed chooser
   # look as if the old stale row were still current. Providers that did not answer
   # live keep their persisted rows so a transient outage never empties the chooser.
   live_exact=[dict(src) for src in live if isinstance(src,dict) and self._release_matches_entry(entry,src) and str(src.get('kind') or '').casefold()!='metadata']
   live_providers=authoritative|{str(src.get('provider') or '').strip() for src in live_exact if str(src.get('provider') or '').strip()}
   combined=[src for src in stored if str(src.get('provider') or '').strip() not in live_providers] + live_exact
   rows=[];seen=set()
   for src in combined:
    if not isinstance(src,dict) or not self._release_matches_entry(entry,src):continue
    if str(src.get('kind') or '').casefold()=='metadata':continue
    pid=str(src.get('provider') or '').strip();sid=str(src.get('id') or '').strip()
    if not pid or not sid:continue
    # A GameSourceHub release keeps its id whichever source lists it: the same release reached twice is listed once.
    identity=('gsh-release',sid) if sid.startswith('gsh-') and '-rel:' in sid else (pid,sid)
    if identity not in seen:seen.add(identity);rows.append(dict(src))
   from .release_artifacts import offered;rows,empty=offered(self,rows)   # A release that gave nothing to download is left out a while
   providers={}
   for src in rows:
    name=str(src.get('origin_source') or src.get('provider') or 'source')
    providers[name]=providers.get(name,0)+1
   return {'ok':True,'fresh_release_list':bool(authoritative),'catalog_id':entry.get('id'),'title':entry.get('title'),'items':rows,'count':len(rows),'catalog_count':len(entry.get('sources') or []),'provider_counts':providers,**({'without_artifact':empty} if empty else {}),**({} if rows else release_set_aside(entry))}
