"""Decky RPC surface grouped by domain.

Methods intentionally keep their historical names/signatures so the frontend and
third-party tooling do not observe the internal split.
"""
from .common import to_thread as _t
from ..providers.catalog_federation import federation_preview, import_federated_catalogs
from ..core.i18n import tr


class ProviderRpcMixin:
    async def get_federated_catalogs(self, source_id: str):
        if self.app is None: return {'ok':False,'error':tr('Le Catalogue ne répond pas encore', 'The Catalog is not answering yet'),'items':[]}
        return await _t(federation_preview, self.app.providers, source_id)

    async def import_federated_catalogs(self, source_id: str):
        if self.app is None: return {'ok':False,'error':tr('Le Catalogue ne répond pas encore', 'The Catalog is not answering yet')}
        return await _t(import_federated_catalogs, self.app.providers, source_id)

    async def get_providers(self): return [] if self.app is None else await _t(self.app.providers.describe)

    async def gamesourcehub_media_status(self): return {'ok':False,'configured':False,'services':[]} if self.app is None else await _t(self.app.gamesourcehub_media_status)

    async def test_source(self, url: str, source_type: str = 'auto'): return await _t(self.app.providers.test, url, source_type)

    async def test_source_config(self, config: dict): return await _t(self.app.providers.test_config, config)

    async def add_source(self, provider_id: str, name: str, url: str, source_type: str = 'auto'):
        return await _t(self.app.providers.add, provider_id, name, url, source_type)

    async def add_source_config(self, config: dict): return await _t(self.app.providers.add_config, config)

    async def validate_and_add_source_config(self, config: dict): return await _t(self.app.providers.validate_and_add_config, config)

    async def get_source_config(self, provider_id: str): return await _t(self.app.providers.get_config, provider_id)

    async def update_source_config(self, provider_id: str, config: dict): return await _t(self.app.providers.update_config, provider_id, config)

    async def validate_and_update_source_config(self, provider_id: str, config: dict): return await _t(self.app.providers.validate_and_update_config, provider_id, config)

    async def retest_source(self, provider_id: str): return await _t(self.app.providers.test_existing, provider_id)

    async def refresh_source(self, provider_id: str): return await self.app.refresh_source(provider_id)

    async def start_source_refresh_job(self, provider_id: str): return await _t(self.app.start_source_refresh_job, provider_id)

    async def source_refresh_job_status(self):
        if self.app is None: return {'phase':'idle','error':tr('Le Catalogue ne répond pas encore', 'The Catalog is not answering yet')}
        return self.app.source_refresh_job_status()

    async def get_catalog_release_choices(self, catalog_id: str): return await self.app.catalog_release_choices(catalog_id)

    async def remove_source(self, provider_id: str): return await _t(self.app.providers.remove, provider_id)

    async def toggle_source(self, provider_id: str, enabled: bool): return await _t(self.app.providers.toggle, provider_id, enabled)

    async def move_source(self, provider_id: str, delta: int): return await _t(self.app.providers.move, provider_id, delta)

    async def export_sources(self): return await _t(self.app.providers.export_config)

    async def import_sources(self, payload: str): return await _t(self.app.providers.import_config, payload)

    async def export_sources_file(self): return await _t(self.app.providers.export_file, self.app.home / 'Games/GameDeck/sources-backup.json')

    async def import_sources_file(self): return await _t(self.app.providers.import_file, self.app.home / 'Games/GameDeck/sources-backup.json')

    async def import_sources_path(self, path: str): return await _t(self.app.import_sources_path, path)

    async def itch_login(self, provider_id: str, api_key: str): return await _t(self.app.providers.itch_login, provider_id, api_key)

    async def itch_login_file(self, provider_id: str, path: str): return await _t(self.app.itch_login_file, provider_id, path)

    async def get_provider_registry_status(self):
        if self.app is None:
            return self._backend_unavailable()
        return await _t(self.app.registry_status)

    async def configure_provider_registry(self, url: str, key_id: str, public_key: str, enabled: bool = True): return await _t(self.app.registry_configure, url, key_id, public_key, enabled)

    async def configure_provider_registry_file(self, path: str): return await _t(self.app.registry_configure_file, path)

    async def list_provider_registry(self): return await _t(self.app.registry_list)

    async def install_registry_provider(self, provider_id: str): return await _t(self.app.registry_install, provider_id)

    async def uninstall_registry_provider(self, provider_id: str): return await _t(self.app.registry_uninstall, provider_id)

    async def rollback_registry_provider(self, provider_id: str): return await _t(self.app.registry_rollback, provider_id)
