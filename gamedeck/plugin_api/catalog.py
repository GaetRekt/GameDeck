"""Decky RPC surface grouped by domain; historical method names/signatures stay stable."""
from .common import to_thread as _t
from ..core.update_decline import set_aside as _set_update_aside
from ..core.executable_recovery import executable_recovery_candidates, set_executable_recovery, record_adopted_executable_recovery, rollback_executable_recovery
from ..services.linuxrulez_layout import linuxrulez_layout_status, repair_linuxrulez_layout
from ..services.linuxrulez_contamination import linuxrulez_contamination_status, clean_linuxrulez_contamination
class CatalogRpcMixin:
    async def sync_catalog(self): return await _t(self.app.run_catalog_sync_job)
    async def start_catalog_sync_job(self): return await _t(self.app.start_catalog_sync_job, 'manual')

    async def catalog_sync_job_status(self):
        if self.app is None:
            return {'phase': 'idle', 'error': self._backend_unavailable()['error']}
        return self.app.catalog_sync_job_status()

    async def start_catalog_enrich_job(self, limit: int = 100): return await _t(self.app.start_catalog_enrich_job, limit)

    async def get_catalog_jobs(self):
        if self.app is None:
            return {'ok': False, 'sync': {'phase': 'idle'}, 'enrich': {'phase': 'idle'}, 'metadata': {'phase': 'idle'}, **self._backend_unavailable()}
        return self.app.catalog_jobs()

    async def get_catalog(self, include_stale: bool = True): return [] if self.app is None else await _t(self.app.catalog.list, include_stale)

    async def get_catalog_overview(self, limit: int = 20): return {'ok':False,'count':0,'providers':[],'rows':[]} if self.app is None else await _t(self.app.catalog_overview, limit)

    async def get_catalog_light(self): return [] if self.app is None else await _t(self.app.catalog.light)

    async def get_catalog_steam_projection(self, catalog_ids: list = None): return [] if self.app is None else await _t(self.app.catalog.steam_projection, catalog_ids)

    async def get_catalog_light_since(self, known: str = ''): return {'ok': True, 'unchanged': True, 'version': str(known or 'bootstrap'), 'backend_ready': False} if self.app is None else await _t(self.app.catalog.light_since, known)

    async def get_catalog_saves(self, catalog_id: str): return await _t(self.app.catalog_saves, catalog_id)

    async def backup_catalog_saves(self, catalog_id: str): return await _t(self.app.backup_catalog_saves, catalog_id)

    async def restore_catalog_saves(self, catalog_id: str, snapshot_id: str): return await _t(self.app.restore_catalog_saves, catalog_id, snapshot_id)

    async def get_catalog_windows_deps(self, catalog_id: str): return await _t(self.app.catalog_windows_deps, catalog_id)

    async def install_catalog_windows_deps(self, catalog_id: str): return await _t(self.app.install_catalog_windows_deps, catalog_id)

    async def get_catalog_info(self): return await _t(self.app.catalog.info)

    async def cleanup_catalog_stale(self, max_age_days: int = 30, force: bool = False): return await _t(self.app.cleanup_catalog_stale, max_age_days, force)

    async def query_library(self, query: str = '', filters: dict = None, sort: str = 'title', descending: bool = False, limit: int = 500): return await _t(self.app.query_library, query, filters or {}, sort, descending, limit)

    async def query_library_page(self, query: str = '', filters: dict = None, sort: str = 'title', descending: bool = False, offset: int = 0, limit: int = 80): return await _t(self.app.query_library_page, query, filters or {}, sort, descending, offset, limit)

    async def set_library_pref(self, catalog_id: str, patch: dict): return await _t(self.app.set_library_pref, catalog_id, patch)

    async def watch_catalog_availability(self, steam_appid: int, title: str = ''): return await _t(self.app.watch_catalog_availability, steam_appid, title)

    async def unwatch_catalog_availability(self, steam_appid: int): return await _t(self.app.unwatch_catalog_availability, steam_appid)

    async def get_catalog_availability_watch(self, steam_appid: int = 0): return await _t(self.app.catalog_availability_watch, steam_appid)

    async def consume_catalog_availability_hits(self): return {'ok':True,'items':[]} if self.app is None else await _t(self.app.consume_catalog_availability_hits)

    async def get_catalog_entry(self, catalog_id: str): from ..core.discovery_card_entry import catalogue_entry; return await _t(catalogue_entry, self.app.catalog, catalog_id)

    async def get_catalog_by_appid(self, app_id: int): return await _t(self.app.catalog.by_appid, app_id)

    async def get_catalog_by_store_appid(self, app_id: int): return await _t(self.app.catalog.by_store_appid, app_id)

    async def search_steam_catalog(self, query: str, limit: int = 8): return await _t(self.app.search_steam_catalog, query, limit)
    async def wait_identity_platforms(self, since: int = -1, timeout: float = 20): from ..core.identity_platforms import wait_for; return await _t(wait_for, self.app, since, timeout)
    async def search_catalog(self, query: str, limit: int = 12): return await _t(self.app.search_catalog, query, limit)

    async def match_existing_shortcut(self, info: dict): return await _t(self.app.match_existing_shortcut, info)

    async def adopt_existing_shortcut(self, catalog_id: str, info: dict): return await _t(self.app.adopt_existing_shortcut, catalog_id, info)

    async def get_native_steam_install_status(self, catalog_id: str, app_id: int): return await _t(self.app.native_steam_install_status, catalog_id, app_id)

    async def link_native_steam_install(self, catalog_id: str, app_id: int): return await _t(self.app.link_native_steam_install, catalog_id, app_id)

    async def refresh_adopted_shortcut(self, catalog_id: str, info: dict): return await _t(self.app.refresh_adopted_shortcut, catalog_id, info)

    async def get_executable_recovery_for_catalog(self, catalog_id: str): return await _t(executable_recovery_candidates, self.app, catalog_id)

    async def set_executable_recovery_for_catalog(self, catalog_id: str, path: str): return await _t(set_executable_recovery, self.app, catalog_id, path)

    async def record_adopted_executable_recovery_for_catalog(self, catalog_id: str, previous: str, path: str): return await _t(record_adopted_executable_recovery, self.app, catalog_id, previous, path)

    async def rollback_executable_recovery_for_catalog(self, catalog_id: str): return await _t(rollback_executable_recovery, self.app, catalog_id)

    async def set_adopted_version(self, catalog_id: str, version: str): return await _t(self.app.set_adopted_version, catalog_id, version)

    async def detach_catalog(self, catalog_id: str): return await _t(self.app.detach_catalog, catalog_id)

    async def get_catalog_shortcut_payload(self, catalog_id: str): return await _t(self.app.catalog_shortcut_payload, catalog_id)
    async def get_catalog_shortcut_payloads(self, catalog_ids: list): return await _t(self.app.catalog_shortcut_payloads, catalog_ids)

    async def set_catalog_steam_appid(self, catalog_id: str, app_id: int): return await _t(self.app.catalog.set_steam_appid, catalog_id, app_id)

    async def clear_catalog_steam_appid(self, catalog_id: str): return await _t(self.app.catalog.clear_steam_appid, catalog_id)
    async def clear_catalog_steam_appids_batch(self, catalog_ids: list): return await _t(self.app.catalog.clear_steam_appids_batch, catalog_ids)

    async def get_catalog_artwork(self, catalog_id: str, kind: str, known_key: str = '', only_missing: bool = False, account_id: int = 0, app_id: int = 0): return await self.app.catalog_artwork(catalog_id, kind, known_key, only_missing, account_id, app_id)
    async def prefetch_catalog_media(self, catalog_id: str, kinds: list = None): return await self.app.prefetch_catalog_media(catalog_id, kinds or ['hero','header','logo'])
    async def install_catalog(self, catalog_id: str, provider: str = '', source_id: str = '', options: dict = None): from ..domains.install_next_method import install_catalog_or_next; return await install_catalog_or_next(self.app, catalog_id, provider, source_id, options or {})

    async def update_catalog(self, catalog_id: str, provider: str = '', source_id: str = '', options: dict = None): return await self.app.update_catalog(catalog_id, provider, source_id, {k: v for k, v in (options or {}).items() if k != 'automatic'})   # automatic: the synchronisation's own

    async def get_catalog_updates(self): from ..domains.update_platform_guard import confirmed_updates; return [] if self.app is None else await confirmed_updates(self.app)

    async def get_catalog_update_backups(self, catalog_id: str): return await _t(self.app.catalog_update_backups, catalog_id)

    async def rollback_catalog_update(self, catalog_id: str): return await self.app.rollback_catalog_update(catalog_id)

    async def reset_catalog_update_marker(self, catalog_id: str): return await self.app.reset_catalog_update_marker(catalog_id)

    async def verify_catalog(self, catalog_id: str): return await self.app.verify_catalog(catalog_id)

    async def repair_catalog(self, catalog_id: str): return await self.app.repair_catalog_logged(catalog_id)

    async def get_linuxrulez_layout_status(self, catalog_id: str): return await _t(linuxrulez_layout_status, self.app, catalog_id)

    async def repair_linuxrulez_layout(self, catalog_id: str): return await _t(repair_linuxrulez_layout, self.app, catalog_id)

    async def get_linuxrulez_contamination_status(self, catalog_id: str): return await _t(linuxrulez_contamination_status, self.app, catalog_id)

    async def clean_linuxrulez_contamination(self, catalog_id: str): return await _t(clean_linuxrulez_contamination, self.app, catalog_id)

    async def get_update_safety_status(self): return await _t(self.app.update_safety_status)
    async def clear_update_backups(self, catalog_id: str = ''): return await _t(self.app.clear_update_backups, catalog_id)

    async def uninstall_catalog(self, catalog_id: str, allow_adopted_external: bool = False): return await self.app.uninstall_catalog(catalog_id, allow_adopted_external)
    async def forget_missing_game(self, game_id: str): from ..domains.forget_missing import forget_missing_game; return await _t(forget_missing_game, self.app, game_id)   # its folder was removed by hand
    async def launch_catalog(self, catalog_id: str, force: bool = False): return await _t(self.app.launch_catalog, catalog_id, force)
    async def set_catalog_update_aside(self, catalog_id: str, aside: bool = True): return await _t(_set_update_aside, self.app.library, self.app.catalog, catalog_id, bool(aside))   # The game's page sets the offered update aside, or asks for it back

    async def catalog_session_event(self, app_id: int, running: bool): return await _t(self.app.catalog_session_event, app_id, running)
    async def reconcile_running_apps(self, app_ids: list): return {'ok': False, 'changed': False} if self.app is None else await _t(self.app.reconcile_running_apps, app_ids)
    async def get_catalog_extras(self, catalog_id: str):
        x = self.app.extras; return await _t(lambda: {'ok': True, 'config': x.config(catalog_id), 'capabilities': x.capabilities(catalog_id), 'achievements': x.achievements(catalog_id)})

    async def update_catalog_extras(self, catalog_id: str, patch: dict): return await _t(self.app.update_catalog_extras, catalog_id, patch)

    async def get_catalog_dlcs(self, catalog_id: str): return await self.app.extras.dlcs(catalog_id)

    async def apply_catalog_dlcs(self, catalog_id: str): return await self.app.extras.apply_dlcs(catalog_id)

    async def catalog_cloud_sync(self, catalog_id: str, direction: str): return await self.app.extras.cloud_sync(catalog_id, direction)

    async def set_catalog_store_appid(self, catalog_id: str, app_id: int): return await _t(self.app.catalog.set_store_appid, catalog_id, app_id)
    async def set_catalog_steam_appids_batch(self, mappings: list): return await _t(self.app.catalog.set_steam_appids_batch, mappings)
    async def enrich_catalog_store(self, catalog_id: str, app_id: int = 0): return await self.app.enrich_catalog_store(catalog_id, app_id or None)

    async def enrich_catalog_all(self, limit: int = 100): return await _t(self.app.run_catalog_enrich_job, limit)

    async def auto_match_catalog_store(self, catalog_id: str): return await self.app.auto_match_catalog_store(catalog_id)

    async def catalog_store_suggestions(self, catalog_id: str): return await self.app.catalog_store_suggestions(catalog_id)

    async def start_catalog_auto_match(self, limit: int = 0, force: bool = False): return await _t(self.app.start_catalog_auto_match, limit, bool(force))

    async def catalog_auto_match_status(self):
        if self.app is None:
            return {'phase': 'idle', 'error': self._backend_unavailable()['error']}
        return self.app.catalog_auto_match_status()

    async def cancel_catalog_auto_match(self):
        if self.app is None:
            return self._backend_unavailable()
        return self.app.cancel_catalog_auto_match()

    async def get_catalog_news(self, catalog_id: str, count: int = 4, language: str = 'english'): return await _t(self.app.catalog_news, catalog_id, count, language)

    async def steamgriddb_status(self):
        if self.app is None:
            return {'ok': False, 'enabled': False, 'error': self._backend_unavailable()['error']}
        return self.app.steamgriddb_status()

    async def steamgriddb_import_key_file(self, path: str): return await _t(self.app.import_steamgriddb_key_file, path)

    async def steamgriddb_test(self): return await _t(self.app.steamgriddb_test)

    async def seed_steam_runtime_index(self, rows: list): return await _t(self.app.seed_steam_runtime_index, rows)
    async def catalog_metadata_updates(self, offset: int = 0, limit: int = 512, kind: str = 'metadata'): return await _t(self.app.catalog_metadata_updates, offset, limit, kind)

    async def enrich_catalog_sgdb(self, catalog_id: str): return await self.app.enrich_catalog_sgdb(catalog_id)

    async def enrich_catalog_external(self, catalog_id: str, force: bool = True): return await _t(self.app.enrich_catalog_external, catalog_id, force)

    async def get_catalog_metadata_diagnostic(self, catalog_id: str, refresh: bool = True, repair: bool = False): return await self.app.catalog_metadata_diagnostic(catalog_id, bool(refresh), bool(repair))

    async def test_external_metadata(self): return await _t(self.app.test_external_metadata)
