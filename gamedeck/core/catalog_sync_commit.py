"""Catalogue synchro commit: merge under the store lock, then release memory off-loop.

an earlier version moved this out of ``catalog_sync`` and made it cheaper on large catalogues:

* the synchro hands its own parse of ``catalog.json`` to the merge, which reuses it only
  when the file is still the exact version it came from (inode + mtime_ns + size checked
  under the lock) instead of decoding the same 30-100 MiB a second time;
* every large container the synchro owns (previous parse, rows, groups, merged doc) is
  emptied in bounded slices on a worker thread — never freed in one cascade on the
  event-loop thread, which froze Decky for the whole deallocation.
"""
import asyncio

from .catalog_perf import catalog_worker_guard
from .catalog_sync_guard import prune_absent_games; from .catalog_memory import recall, remember
from .gil_friendly import release_owned
from .memory_trim import trim_process_memory
def _release_and_trim(groups,old):
    release_owned(groups,old.get('games') if isinstance(old,dict) else None,old)
    trim_process_memory(0)   # a synchro just freed the previous catalogue: hand pages back
class CatalogSyncCommitMixin:
    async def _previous_snapshot(self):
        """Return ``(file_identity, parsed_doc)`` of the current catalogue."""
        identity=getattr(self,'_file_identity',None)
        key=await asyncio.to_thread(identity) if callable(identity) else None
        return key,await asyncio.to_thread(self._doc)

    async def _release_after_commit(self,groups,old):
        """Release ``groups`` and the previous parse once ``_merge_locked`` returned."""
        await asyncio.to_thread(_release_and_trim,groups,old)

    async def _release_aborted_sync(self,old,*owned):
        """Drop exclusively-owned sync buffers off Decky's event-loop thread."""
        await asyncio.to_thread(release_owned,*owned,old.get('games') if isinstance(old,dict) else None,old)

    def _merge_locked(self,groups,health,total_rows,previous=None):
        with catalog_worker_guard(), self.store.lock:
            self.drop_read_cache()  # Drop derivable UI parse first (OOM guard, index still serves reads)
            reuse=None
            if isinstance(previous,tuple) and len(previous)==2 and previous[0] is not None and isinstance(previous[1],dict):
                try:reuse=previous[1] if self._file_identity()==previous[0] else None
                except Exception:reuse=None
            self._merge_previous_doc=recall(self,reuse,groups)  # What removed entries had learned comes back with them.
            try:result=self._merge(groups,health,total_rows)
            finally:self._merge_previous_doc=None
            doc=d if isinstance(d:=getattr(self,'_last_merged_doc',None),dict) else self._doc();self._last_merged_doc=None  # reuse in-memory doc, no 18 MB re-parse
            raw=prune_absent_games(doc);pruned,removed,local_only=remember(self,doc,*raw)
            if raw[1] or local_only:self.store.save(pruned)
            if not isinstance(result,dict):result={'ok':True}
            result['purged_absent']=len(removed);result['retained_local_only']=len(local_only)
            result['games']=len(pruned.get('games') or [])
            if 'count' in result:result['count']=result['games']
            result['removed_catalog_ids']=removed if len(removed)<=2048 else []
            if len(removed)>2048:result['removed_catalog_ids_overflow']=True
            self._seed_read_cache(pruned)
        return result

    def _seed_read_cache(self,doc):
        """The merged (saved) document becomes the read cache — the first UI read after
        a synchro re-parsed all of catalog.json (seconds, a second copy in RAM at 300+ MiB)."""
        build=getattr(self,'_build_read_cache',None)
        key=getattr(self.store,'_last_saved_identity',None)
        if key is None or not callable(build) or key!=self._file_identity():return False
        try:build(key,doc=doc)
        except Exception:
            self._rc=None
            return False
        return True
