"""Fast paths for provider catalogue synchronisation."""
import asyncio

from .catalog_sync_guard import count_rows_for_provider


class CatalogSyncProviderFastMixin:
    async def _catalog_provider_rows(self, provider, pid, progress=None):
        """Validate rows while borrowing normalized manifest snapshots when available."""
        snapshot = getattr(provider, 'catalog_snapshot_rows', None)
        borrowed = snapshot() if callable(snapshot) else None
        if isinstance(borrowed, list):
            return await asyncio.to_thread(self._prepare_provider_rows, borrowed, pid)
        rows = await self._provider_call(provider.search, '', progress=progress)
        if not isinstance(rows, list):
            rows = []
        box = [rows]
        prepared, _ = await asyncio.to_thread(self._prepare_owned_rows, box, pid)
        return prepared

    async def _unchanged_provider_result(self, provider, pid, old, health, report):
        unchanged = getattr(provider, 'catalog_refresh_unchanged', None)
        if not callable(unchanged) or not unchanged():
            return None
        saved = health.get(pid) if isinstance(health.get(pid), dict) else {}
        provider_count = int(saved.get('count') or 0)
        if not provider_count:
            provider_count = await asyncio.to_thread(count_rows_for_provider, old, pid)
        count = len(old.get('games') or [])
        try:
            await asyncio.to_thread(self.providers.note_health, pid, ok=True, count=provider_count, event='sync')
        except Exception:
            pass
        report(phase='done', current='', rows=provider_count, games=count, provider_phase='unchanged')
        await self._release_aborted_sync(old)
        return {'ok': True, 'unchanged': True, 'provider': pid, 'provider_count': provider_count,
                'count': count, 'games': count, 'purged_absent': 0, 'retained_local_only': 0,
                'removed_catalog_ids': []}


__all__ = ['CatalogSyncProviderFastMixin']
