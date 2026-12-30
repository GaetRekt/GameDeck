from .common import to_thread as _t
from ..core.steam_artwork_presence import landscape_portrait_slots
from ..services.steam_game_covers import steam_game_cover

class CatalogPopulationRpcMixin:
    async def get_catalog_light_page(self, known: str = '', version: str = '', offset: int = 0): return {'ok': True, 'unchanged': True, 'version': str(known or 'bootstrap'), 'backend_ready': False} if self.app is None else await _t(self.app.catalog.light_page, known, version, offset)
    async def start_steam_catalog_population(self, artwork: bool = True, resume_hint: dict = None): return await _t(self.app.start_steam_catalog_population, bool(artwork), resume_hint or {})
    async def steam_catalog_population_status(self):
        if self.app is None:return {'ok':False,'phase':'idle','active':False,'done':0,'total':0,**self._backend_unavailable()}
        return self.app.steam_catalog_population_status()
    async def claim_steam_catalog_population_batch(self, client_id: str, limit: int = 8): return await _t(self.app.claim_steam_catalog_population_batch, client_id, limit)
    async def commit_steam_catalog_population_batch(self, client_id: str, lease_id: str, stats: dict = None): return await _t(self.app.commit_steam_catalog_population_batch, client_id, lease_id, stats or {})
    async def cancel_steam_catalog_population(self): return await _t(self.app.cancel_steam_catalog_population)
    async def get_catalog_orphan_ids(self, catalog_ids: list):
        from ..core.catalog_steam_orphans import orphan_ids
        return {'ok':False,'ids':[]} if self.app is None else await _t(orphan_ids, self.app, catalog_ids)
    async def get_missing_launchers(self, names: list):  # Shortcuts whose GameDeck launcher file is gone
        from ..core.catalog_steam_orphans import missing_launchers
        return {'ok':False,'names':[]} if self.app is None else await _t(missing_launchers, self.app, names)
    async def release_steam_catalog_population_lease(self, client_id: str): return await _t(self.app.release_steam_catalog_population_lease, client_id)
    # Portrait capsules of recent Steam apps (hashed store paths), for store tiles whose fixed cover URL is missing; for Steam's
    # stand-in made of a banner (`portrait.png`), the game's cover from the online catalogue (core/steam_made_covers)
    async def steam_store_covers(self, appids: list):
        from ..core.steam_made_covers import tile_covers
        return {} if self.app is None else await _t(tile_covers, self.app, appids)
    async def landscape_cover_appids(self, account_id: int): return [] if self.app is None else await _t(landscape_portrait_slots, self.app.home, account_id)
    async def steam_app_artwork(self, store_appid: int, kind: str):   # A standalone client's content wears its Steam game's pictures
        from ..services.catalog_artwork import serve_steam_app_artwork
        return {'ok': False, 'deferred': True} if self.app is None else await serve_steam_app_artwork(self.app, store_appid, kind)
    async def steam_game_cover(self, app_id: int, account_id: int): return {'ok': False, 'deferred': True} if self.app is None else await steam_game_cover(self.app, app_id, account_id)
    async def report_steam_collections(self, result: dict):  # A collection failure reaches the log
        from ..core.steam_collections_report import record
        return {'ok': False} if self.app is None else record(self.app.logs, result)
