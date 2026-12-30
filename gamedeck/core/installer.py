"""Public Installer façade: state plus composed source-specific/finalization policies."""
import shutil
import subprocess
from pathlib import Path

from ..integrations.butlerd import ItchService
from .installer_common import InstallerCommonMixin, SKIP_NAMES, SCRIPT_EXT, HELPER_EXE_RE, MAX_SCAN
from .installer_backends import InstallerBackendMixin
from .installer_finalize import InstallerFinalizeMixin
from .installer_uninstall import InstallerUninstallMixin


class Installer(InstallerBackendMixin, InstallerFinalizeMixin, InstallerUninstallMixin, InstallerCommonMixin):
    def __init__(self, home, library, downloads, steam=None, settings_dir=None, settings=None, logs=None, compat=None, user_context=None):
        self.home = Path(home)
        self.user = user_context
        self.default_root = self.home / 'Games'
        self.legacy_root = self.home / 'Games' / 'GameDeck' / 'Installed'
        if self.user:
            self.user.ensure_dir(self.default_root)
        else:
            self.default_root.mkdir(parents=True, exist_ok=True)
        self.root = self.default_root
        self.library, self.downloads, self.steam = library, downloads, steam
        self.settings_dir = Path(settings_dir or self.home / '.config/gamedeck')
        self.settings = settings
        self.logs = logs
        self.compat = compat
        self.update_safety = None
        self._roots_path = self.settings_dir / 'install-roots.json'

    def _log(self, level, msg):
        if self.logs:
            self.logs.add(level, msg)
