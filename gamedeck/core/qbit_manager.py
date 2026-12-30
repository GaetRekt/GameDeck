"""Controller-only, root-free qBittorrent manager facade."""
from __future__ import annotations

# Compatibility seam: historical tests/extensions monkeypatch
# gamedeck.core.qbit_manager.shutil.which.  shutil is a shared module object, so
# the patch is also observed by qbit_environment and qbit installation helpers.
import shutil  # noqa:F401
import platform  # noqa:F401
import os  # noqa:F401
import time  # noqa:F401
import signal  # noqa:F401
import threading
from pathlib import Path

from .qbit_environment import QbitEnvironmentMixin
from .qbit_install import QbitInstallMixin
from .qbit_runtime import QbitRuntimeMixin
from .qbit_shared import SERVICE, STATIC_BUILDS, pbkdf2_conf_value
from .secure_fetch import download_https, fetch_json


class QbitManager(QbitInstallMixin, QbitRuntimeMixin, QbitEnvironmentMixin):
    def __init__(self, home, settings, staging_root, logs=None, user_context=None):
        self.home = Path(home)
        self.settings = settings
        self.staging_root = Path(staging_root)
        self.logs = logs
        self.user = user_context
        self.base = self.home / '.local/share/gamedeck/qbittorrent'
        self.managed_bin = self.base / 'qbittorrent-nox'
        self.profile = self.base / 'profile'
        self.conf = self.profile / 'qBittorrent/config/qBittorrent.conf'
        self.pidfile = self.base / 'qbittorrent.pid'
        self.unit = self.home / '.config/systemd/user' / SERVICE
        # Never store the external password in Settings.public().
        self.external_backup = self.base / 'external-config-backup.json'
        self._lock = threading.Lock()
        self._job = {'phase': 'idle', 'progress': 0, 'error': ''}

    def _log(self, level, msg):
        if self.logs:
            self.logs.add(level, f'qBittorrent géré : {msg}')

    def _set(self, **kw):
        with self._lock:
            self._job.update(kw)

    def job_state(self):
        with self._lock:
            return dict(self._job)
