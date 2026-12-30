"""Save copies of a game: removing one, and what is not copied. Reading, creating and restoring them live in the
catalogue mixin."""
from .common import to_thread as _t


class SavesRpcMixin:
    async def delete_catalog_save(self, catalog_id: str, snapshot_id: str): return await _t(self.app.delete_catalog_save, catalog_id, snapshot_id)
    async def saves_health(self): return {'ok': False, 'problems': []} if self.app is None else await _t(self.app.saves_health)
    async def copy_catalog_saves(self, catalog_id: str): return {'ok': False, 'error': 'unavailable'} if self.app is None else await _t(self.app.copy_catalog_saves, catalog_id)   # « Copier puis désinstaller »
