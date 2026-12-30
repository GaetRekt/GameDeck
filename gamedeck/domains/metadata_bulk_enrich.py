"""Bounded metadata batch scheduler with non-Steam IGDB fallback.

Separate module so the Steam-specific metadata façade stays small.
"""
import asyncio
import time
from ..core.redaction import redact_text
from .metadata_gsh_batch import gsh_metadata_patches
from ..core.gsh_discovery import discovery_url
from ..core.gsh_metadata_batch import alias_for_entry


class MetadataBulkEnrichMixin:
  @staticmethod
  def _needs_external_facts(entry):
   """Only missing *display facts*, never infer metadata completeness from artwork/AppID."""
   if not isinstance(entry,dict):return False
   e=entry.get('enrichment') if isinstance(entry.get('enrichment'),dict) else {}
   meta=entry.get('metadata') if isinstance(entry.get('metadata'),dict) else {}
   def present(key):return bool(entry.get(key) or e.get(key) or meta.get(key))
   return not (present('genres') and present('description'))

  async def enrich_catalog_all(self,limit=100,progress=None):
   """Bounded *manual* batch: Steam metadata first, IGDB/PCGW for non-Steam/holes.

   GameSourceHub remains the preferred place to enrich a shared large catalog.
   This local job never runs on each Store browse, never creates Steam entries,
   respects provider backoff and writes metadata in batches to avoid UI stalls.
   """
   try:limit=max(1,min(1000,int(limit or 100)))
   except (TypeError,ValueError):limit=100
   rows=await asyncio.to_thread(self.catalog.list,False)
   known=[e for e in rows if e.get('store_appid')]
   steam=[e for e in known if not self._store_metadata_complete(e)
          and not (str((e.get('enrichment') or {}).get('metadata_source_fallback') or '') == 'gamesourcehub'
                   and not self._needs_external_facts(e))]
   steam_ids={e.get('id') for e in steam}
   external_enabled=bool(self.external_meta.enabled())
   # GSH's published SQLite metadata is usable even if local IGDB/PCGW
   # credentials are unavailable or the external-metadata toggle is off.
   try:gsh_available=bool(discovery_url(self))
   except Exception:gsh_available=False
   can_read_external=external_enabled or gsh_available
   # Include non-Steam games (IGDB/PCGW) and Steam games whose existing enrichment
   # is marked "complete" despite missing genres/description. Never re-Steam-fetch
   # a completed entry just to chase its missing IGDB facts.
   external_nonsteam=[e for e in rows if not e.get('store_appid') and self._needs_external_facts(e)
                      and (external_enabled or alias_for_entry(e))] if can_read_external else []
   external_completed=[e for e in known if e.get('id') not in steam_ids and self._needs_external_facts(e)] if can_read_external else []
   external=external_nonsteam+external_completed
   # Reserve up to a quarter of every large batch for *non-Steam* games so
   # they are not starved by thousands of incomplete Steam records. Entries
   # already marked Steam-complete are visited once primary Steam work ends.
   if steam and external_nonsteam and limit >= 4:
    n_external=min(len(external_nonsteam),max(1,limit//4))
    candidates=[('steam',e) for e in steam[:limit-n_external]]+[('external',e) for e in external_nonsteam[:n_external]]
    remaining=limit-len(candidates)
    if remaining:candidates += [('steam',e) for e in steam[limit-n_external:limit-n_external+remaining]]
   else:candidates=[('steam',e) for e in steam[:limit]]+[('external',e) for e in external[:max(0,limit-len(steam))]]
   # Shared GameSourceHub index: one metadata GET for the explicit batch,
   # never 100 IGDB calls just to fill already-published categories.
   gsh_patches=await asyncio.to_thread(gsh_metadata_patches,self,[e for _,e in candidates])
   skipped=len(rows)-len(steam)-len(external)
   already=len(known)-len(steam)
   done=0;failed=0;pending={};last=time.monotonic();cost=0.0
   stop_event=getattr(self,'_maintenance_stop',None)
   def stopping():return bool(stop_event and stop_event.is_set())
   def flush():
    nonlocal pending,last,cost
    if stopping():pending={};last=time.monotonic();return
    if pending:
     started=time.monotonic();self.catalog.apply_metadata_batch(pending);pending={};cost=time.monotonic()-started
    last=time.monotonic()
   def report(index,entry):
    if not progress:return
    try:progress({'phase':'running','done':index,'total':len(candidates),'current':str(entry.get('title') or entry.get('id') or ''),'enriched':done,'failed':failed,'skipped':skipped,'already':already})
    except Exception:pass
   report(0,{})
   try:
    for index,(mode,e) in enumerate(candidates,1):
     if stopping():break
     report(index-1,e)
     patch=dict(gsh_patches.get(str(e.get('id'))) or {});ok=bool(patch.get('metadata') or patch.get('artwork'))
     prefilled={**e,'enrichment':{**dict(e.get('enrichment') or {}),**dict(patch.get('metadata') or {})}}
     if mode=='steam' and self._needs_external_facts(prefilled):
      try:
       try:res=await self.store_metadata.enrich(e['id'],e.get('store_appid'),entry=e,persist=False)
       except TypeError:res=await self.store_metadata.enrich(e['id'],e.get('store_appid'),entry=e)
       if res.get('ok') and res.get('metadata'):
        patch={'store_appid':res.get('store_appid') or e.get('store_appid'),
               'metadata':{**dict(patch.get('metadata') or {}),**res['metadata']},
               'artwork':{**dict(patch.get('artwork') or {}),**(res.get('artwork') or {})}}
        ok=True
      except Exception as ex:
       try:await asyncio.to_thread(self.logs.add,'warning',f'catalog enrich Steam {e.get("id")}: {redact_text(ex)}')
       except Exception:pass
     # Never call external providers when the Steam response already supplied
     # the missing fields; an IGDB fallback is allowed for unsupported Steam IDs.
     projected={**e,'enrichment':{**(e.get('enrichment') or {}),**(patch.get('metadata') or {})}}
     if external_enabled and (mode=='external' or self._needs_external_facts(projected)):
      try:
       try:external_result=await asyncio.to_thread(self.external_meta.lookup,e,False,True)
       except TypeError:external_result=await asyncio.to_thread(self.external_meta.lookup,e,False)
       if external_result and isinstance(external_result.get('metadata'),dict):
        patch['metadata']=self._merge_external_metadata({**(e.get('enrichment') or {}),**(patch.get('metadata') or {})},external_result['metadata'])
        if external_result.get('artwork'):patch['artwork']={**(external_result.get('artwork') or {}),**(patch.get('artwork') or {})}
        if external_result.get('steam_appid') and not e.get('store_appid'):patch['store_appid']=external_result['steam_appid']
        if mode=='external':
         patch['metadata'].pop('name',None);patch['metadata'].pop('match_score',None)
        ok=True
      except Exception as ex:
       try:await asyncio.to_thread(self.logs.add,'warning',f'catalog enrich IGDB/PCGW {e.get("id")}: {redact_text(ex)}')
       except Exception:pass
     if stopping():break
     if ok and patch.get('metadata'):
      pending[e['id']]=patch;done+=1
     else:failed+=1
     if len(pending)>=200 or time.monotonic()-last>=max(10.0,min(180.0,cost*15.0)):
      await asyncio.to_thread(flush)
     report(index,e)
   finally:
    await asyncio.to_thread(flush)
    if external_enabled:
     try:await asyncio.to_thread(self.external_meta.save)
     except Exception:pass
   interrupted=stopping()
   return {'ok':failed==0 and not interrupted,'interrupted':interrupted,'enriched':done,'failed':failed,'skipped':skipped,'already':already,
           'candidate_store':len(steam),'candidate_external':len(external),'batch_store':sum(m=='steam' for m,_ in candidates),'batch_external':sum(m=='external' for m,_ in candidates)}
