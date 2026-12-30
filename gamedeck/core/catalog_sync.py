import asyncio
import inspect
import time

from .catalog_perf import catalog_worker_guard
from .gil_friendly import release_owned
from .catalog_sync_sources import CatalogSyncSourcesMixin
from .catalog_sync_provider import CatalogSyncProviderMixin
from .catalog_sync_enrichment import CatalogSyncEnrichmentMixin
from .catalog_sync_guard import count_rows_for_provider, rows_for_provider, suspicious_provider_shrink, shrink_error
from .catalog_sync_services import provider_catalog_meta
from .redaction import redact_text; from .i18n import tr


class CatalogSyncMixin(CatalogSyncProviderMixin, CatalogSyncSourcesMixin, CatalogSyncEnrichmentMixin):
    @staticmethod
    async def _provider_call(method, *args, progress=None):
        """Call provider methods with progress only when their public signature supports it."""
        try:
            params=inspect.signature(method).parameters
        except (TypeError,ValueError):
            params={}
        if progress is not None and 'progress' in params:
            return await method(*args, progress=progress)
        return await method(*args)

    @staticmethod
    def _prepare_provider_rows(rows,pid):
        """Validate/copy provider rows without blocking the Decky event loop."""
        with catalog_worker_guard():
            out=[]
            for index,row in enumerate(rows or [],1):
                if not isinstance(row,dict) or not row.get('title') or not row.get('id'):
                    continue
                if 'provider' in row:item=row
                else:item=dict(row);item['provider']=pid
                out.append(item)
                if not (index & 127): time.sleep(0)
            return out

    @staticmethod
    def _rows_except_provider(doc,pid):
        """Flatten a previous catalogue minus one provider."""
        out=[]
        for game in (doc or {}).get('games') or []:
            for src in game.get('sources') or []:
                if str(src.get('provider') or '')==str(pid):
                    continue
                out.append(dict(src))
        return out


    async def sync(self,progress=None):
        groups={}; health={}; total_rows=0; all_rows=[]
        old_key,old=await self._previous_snapshot()  # Reused by the merge if unchanged
        stop_event=getattr(self,'cancel_event',None)
        def stopping():return bool(stop_event and stop_event.is_set())
        async def ensure_running():
            if stopping():
                await self._release_aborted_sync(old,all_rows,groups)
                raise RuntimeError(tr('Synchronisation interrompue par arrêt du Catalogue', 'Synchronisation interrupted: the Catalog is shutting down'))
        await ensure_running()
        enabled=[(pid,p) for pid,p in self.providers.providers.items() if getattr(p,'enabled',True)]
        def report(**patch):
            if not progress:return
            try:progress(dict(patch))
            except Exception:pass
        report(phase='providers',done=0,total=len(enabled),current='')
        for index,(pid,p) in enumerate(enabled,1):
            await ensure_running()
            report(phase='providers',done=index-1,total=len(enabled),current=str(pid))
            try:
                # An explicit sync must see new remote entries: force-refresh cached catalogs.
                def provider_progress(event):
                    event=dict(event or {})
                    report(phase='providers',done=index-1,total=len(enabled),current=str(pid),provider_phase=str(event.get('phase') or ''),
                           bytes_done=int(event.get('bytes_done') or 0),bytes_total=int(event.get('bytes_total') or 0),
                           items_done=int(event.get('items_done') or 0),items_total=int(event.get('items_total') or 0),rows=total_rows)
                refresh_error=None
                if hasattr(p,'refresh') and hasattr(p,'_stale'):
                    try:await self._provider_call(p.refresh,progress=provider_progress)
                    except Exception as e:
                        refresh_error=e
                        await asyncio.to_thread(self.logs.add,'error',f'catalog refresh {pid}: {redact_text(e)}')
                prepared=await self._catalog_provider_rows(p,pid,provider_progress)
                # Previous rows are copied only when they are actually preserved.
                previous_count=await asyncio.to_thread(count_rows_for_provider,old,pid);fresh_count=len(prepared)
                if refresh_error is not None and previous_count:
                    previous_rows=await asyncio.to_thread(rows_for_provider,old,pid)
                    error=tr(f'Rafraîchissement de {pid} en échec: {redact_text(refresh_error)}. Catalogue précédent conservé.', f'Refresh of {pid} failed: {redact_text(refresh_error)}. Previous catalog kept.')
                    health[pid]={'ok':False,'error':error,'count':fresh_count,'previous_count':previous_count,'preserved':True,'refresh_failed':True}
                    total_rows+=previous_count;all_rows.extend(previous_rows)
                    try:await asyncio.to_thread(self.providers.note_health,pid,ok=False,error=error,count=fresh_count,event='sync')
                    except Exception:pass
                elif suspicious_provider_shrink(previous_count,fresh_count):
                    previous_rows=await asyncio.to_thread(rows_for_provider,old,pid)
                    error=shrink_error(pid,previous_count,fresh_count)
                    health[pid]={'ok':False,'error':error,'count':fresh_count,'previous_count':previous_count,'preserved':True,'suspicious_shrink':True}
                    total_rows+=previous_count;all_rows.extend(previous_rows)
                    try:await asyncio.to_thread(self.providers.note_health,pid,ok=False,error=error,count=fresh_count,event='test')
                    except Exception:pass
                    await asyncio.to_thread(self.logs.add,'warning',error)
                else:
                    health[pid]={'ok':refresh_error is None,'count':fresh_count}
                    if refresh_error is not None:
                        health[pid].update({'error':redact_text(refresh_error),'cached_snapshot':True})
                    total_rows+=fresh_count
                    try:await asyncio.to_thread(self.providers.note_health,pid,ok=refresh_error is None,error=redact_text(refresh_error) if refresh_error else '',count=fresh_count,event='sync')
                    except Exception:pass
                    all_rows.extend(prepared)
                prepared=previous_rows=None
            except Exception as e:
                previous_rows=await asyncio.to_thread(rows_for_provider,old,pid)
                previous_count=len(previous_rows)
                health[pid]={'ok':False,'error':redact_text(e),'count':0,'previous_count':previous_count,'preserved':True}
                total_rows+=previous_count;all_rows.extend(previous_rows)
                try:await asyncio.to_thread(self.providers.note_health,pid,ok=False,error=redact_text(e),count=0,event='sync')
                except Exception:pass
                await asyncio.to_thread(self.logs.add,'error',f'catalog provider {pid}: {redact_text(e)}; snapshot précédent conservé')
            health.setdefault(pid,{}).update(provider_catalog_meta(p,(old.get('providers') or {}).get(pid) if isinstance(old,dict) else None))
            await ensure_running()
            report(phase='providers',done=index,total=len(enabled),current=str(pid),rows=total_rows)
        await ensure_running();prepared=previous_rows=None
        # Identity grouping of every row (release-title parsing, 12 000+ rows) also
        # runs off the asyncio loop — on it, it froze Decky for ~200 ms per synchro.
        try:groups=await asyncio.to_thread(self._group_rows,all_rows)
        except Exception:
            await self._release_aborted_sync(old,all_rows);raise
        await asyncio.to_thread(release_owned,all_rows)  # off-loop, in slices
        await ensure_running()
        # Merge (parse + rebuild + save the whole catalogue) off the asyncio loop.
        report(phase='merge',done=len(enabled),total=len(enabled),current=tr('Fusion du catalogue', 'Merging the catalog'),rows=total_rows)
        await ensure_running()
        try:out=await asyncio.to_thread(self._merge_locked,groups,health,total_rows,(old_key,old))
        except Exception:
            await self._release_aborted_sync(old,groups);raise
        await self._release_after_commit(groups,old);old=None
        await ensure_running()
        report(phase='catalog',done=len(enabled),total=len(enabled),current=tr('Catalogue enregistré', 'Catalog saved'),rows=total_rows,games=out.get('games',0))
        return out
