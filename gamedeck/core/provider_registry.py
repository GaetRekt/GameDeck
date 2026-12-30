"""Public signed provider-registry facade."""
from pathlib import Path

# Historical monkeypatch seams: helper mixins resolve these through this facade.
from .secure_fetch import fetch_json, download_https
from .store import JsonStore
from .provider_registry_common import ProviderRegistryCommonMixin
from .provider_registry_fetch import ProviderRegistryFetchMixin
from .provider_registry_install import ProviderRegistryInstallMixin
from .i18n import tr


class ProviderRegistry(ProviderRegistryInstallMixin, ProviderRegistryFetchMixin, ProviderRegistryCommonMixin):
    """Signed registry + hash-verified provider packages."""

    MAX_FILES = 2000
    MAX_UNPACKED = 128 * 1024 * 1024
    _ROW_KEYS = (
        'id', 'name', 'version', 'path', 'entrypoint', 'class', 'capabilities',
        'permissions', 'sha256', 'tree_sha256', 'gamedeck_min', 'gamedeck_max',
    )

    def __init__(self, settings_dir, providers, logs=None):
        self.settings_dir = Path(settings_dir)
        self.providers = providers
        self.logs = logs
        self.config = JsonStore(self.settings_dir / 'provider-registry.json', {
            'url': '', 'key_id': '', 'public_key': '', 'enabled': False,
        })
        self.root = self.settings_dir / 'provider-packages'
        if self.root.is_symlink():
            raise RuntimeError(tr('Répertoire provider-packages non sûr : lien symbolique refusé', 'Unsafe provider-packages folder: symbolic link refused'))
        self.root.mkdir(parents=True, exist_ok=True)
        if not self.root.is_dir() or self.root.is_symlink():
            raise RuntimeError(tr('Répertoire provider-packages invalide', 'Invalid provider-packages folder'))
        self.state = JsonStore(self.settings_dir / 'provider-packages-state.json', {})
