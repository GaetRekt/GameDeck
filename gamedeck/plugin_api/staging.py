"""Download folders no transfer holds any more: listing them, removing the ones the player names (core/staging_orphans).
« Nettoyage des restes » — the same with the prefixes of no game, one at a time (core/leftovers)."""
from .common import to_thread as _t
from ..core.staging_orphans import list_orphans, remove_orphans


class StagingRpcMixin:
    async def get_staging_orphans(self):
        return {'ok': False, 'items': [], 'bytes': 0} if self.app is None else await _t(list_orphans, self.app.torrent_pipeline)

    async def clean_staging_orphans(self, names: list = None):
        return {'ok': False, 'removed': [], 'refused': [], 'bytes': 0} if self.app is None else await _t(remove_orphans, self.app.torrent_pipeline, names)

    async def get_leftovers(self):
        if self.app is None:
            return {'ok': False, 'items': [], 'bytes': 0}
        from ..core.leftovers import list_leftovers
        return await _t(list_leftovers, self.app)

    async def remove_leftover(self, item_id: str, saves_ok: bool = False):
        if self.app is None:
            return {'ok': False, 'error': 'unknown'}
        from ..core.leftovers import remove_leftover
        return await _t(remove_leftover, self.app, item_id, saves_ok is True)
