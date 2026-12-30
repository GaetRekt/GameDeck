import asyncio

from .redaction import redact_text

from .catalog_sync_guard import count_rows_for_provider, suspicious_provider_shrink, shrink_error
from .catalog_sync_services import provider_catalog_meta
from .gil_friendly import release_owned
from .catalog_sync_commit import CatalogSyncCommitMixin
from .catalog_sync_provider_fast import CatalogSyncProviderFastMixin
from .i18n import tr


class CatalogSyncProviderMixin(CatalogSyncProviderFastMixin, CatalogSyncCommitMixin):
    def _prepare_owned_rows(self,box,pid):
        """Prepare a provider's search result and free it in slices, in the worker
        (``rows=None`` on the loop freed 130 k row copies in one 90–126 ms cascade)."""
        rows=box.pop() if box else None
        try:return self._prepare_provider_rows(rows,pid),len(rows) if isinstance(rows,list) else 0
        finally:
            keep=list(rows) if isinstance(rows,list) else None;rows=None  # never clear a provider-owned list
            release_owned(keep)

    async def sync_provider(self,pid,progress=None):
        """Refresh one provider without discarding the other catalog sources.

        Existing rows from every other provider are retained, while the selected
        provider is rebuilt from a fresh search. This is what the Source Manager
        V2 per-source refresh button uses.
        """
        provider=self.providers.providers.get(pid)
        if not provider:return {'ok':False,'error':'Provider not found'}
        if not getattr(provider,'enabled',True):return {'ok':False,'error':'Provider disabled'}
        old_key,old=await self._previous_snapshot()  # Reused by the merge if unchanged
        groups={};health=dict(old.get('providers') or {})
        all_rows=[];total_rows=0
        def report(**patch):
            if not progress:return
            try:progress(dict(patch))
            except Exception:pass
        def provider_progress(event):
            event=dict(event or {})
            report(phase='provider',current=str(pid),provider_phase=str(event.get('phase') or ''),
                   bytes_done=int(event.get('bytes_done') or 0),bytes_total=int(event.get('bytes_total') or 0),
                   items_done=int(event.get('items_done') or 0),items_total=int(event.get('items_total') or 0),rows=total_rows)
        rows=prepared=None
        try:
            report(phase='provider',current=str(pid),provider_phase='starting')
            if hasattr(provider,'refresh'):
                await self._provider_call(provider.refresh,progress=provider_progress)
            quick=await self._unchanged_provider_result(provider,pid,old,health,report)
            if quick is not None:old=None;return quick
            all_rows=await asyncio.to_thread(self._rows_except_provider,old,pid);total_rows=len(all_rows)
            prepared=await self._catalog_provider_rows(provider,pid,provider_progress);provider_count=len(prepared)
            previous_count=await asyncio.to_thread(count_rows_for_provider,old,pid);fresh_count=len(prepared)
            if suspicious_provider_shrink(previous_count,fresh_count):
                error=shrink_error(pid,previous_count,fresh_count)
                try:await asyncio.to_thread(self.providers.note_health,pid,ok=False,error=error,count=fresh_count,event='test')
                except Exception:pass
                await asyncio.to_thread(self.logs.add,'warning',error)
                count=len(old.get('games') or [])
                await self._release_aborted_sync(old,all_rows,prepared);old=all_rows=prepared=None
                return {'ok':False,'error':error,'preserved':True,'suspicious_shrink':True,'provider':pid,'provider_count':fresh_count,'previous_count':previous_count,'count':count}
            health[pid]={'ok':True,'count':fresh_count,**provider_catalog_meta(provider,(old.get('providers') or {}).get(pid) if isinstance(old,dict) else None)};total_rows+=fresh_count
            try:await asyncio.to_thread(self.providers.note_health,pid,ok=True,count=fresh_count,event='sync')
            except Exception:pass
            all_rows.extend(prepared)
        except Exception as e:
            health[pid]={'ok':False,'error':redact_text(e),'count':0,**provider_catalog_meta(provider,(old.get('providers') or {}).get(pid) if isinstance(old,dict) else None)}
            try:await asyncio.to_thread(self.providers.note_health,pid,ok=False,error=redact_text(e),count=0,event='sync')
            except Exception:pass
            await asyncio.to_thread(self.logs.add,'error',f'catalog provider {pid}: {redact_text(e)}')
            await self._release_aborted_sync(old,all_rows,prepared,rows);old=all_rows=prepared=rows=None
            return {'ok':False,'error':redact_text(e),'count':0}
        report(phase='grouping',current=tr('Regroupement des versions', 'Grouping versions'),rows=total_rows,items_done=0,items_total=total_rows)
        try:groups=await asyncio.to_thread(self._group_rows,all_rows)  # Off the asyncio loop
        except Exception:
            await self._release_aborted_sync(old,all_rows,prepared);raise
        await asyncio.to_thread(release_owned,all_rows,prepared);prepared=None
        report(phase='merge',current=tr('Fusion du catalogue', 'Merging the catalog'),rows=total_rows,items_done=total_rows,items_total=total_rows)
        try:result=await asyncio.to_thread(self._merge_locked,groups,health,total_rows,(old_key,old))
        except Exception:
            await self._release_aborted_sync(old,groups);raise
        await self._release_after_commit(groups,old);old=None
        report(phase='done',current='',rows=total_rows,games=int(result.get('games') or result.get('count') or 0))
        result['provider']=pid;result['provider_count']=provider_count
        return result
