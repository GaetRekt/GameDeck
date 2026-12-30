"""Environment, process and endpoint helpers for managed qBittorrent.

Kept separate from :mod:`qbit_manager` so the public manager remains a small
stateful facade while installation/runtime mixins share one hardened helper
surface.  Methods intentionally retain their historical names on QbitManager
through inheritance.
"""
from __future__ import annotations

import os
import platform
import re
import shutil
import socket
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

from .user_context import safe_write_bytes, safe_write_text
from .i18n import tr


class QbitEnvironmentMixin:
    _VERSION_CACHE = {}

    def _ensure_dir(self, path, mode=None):
        p = Path(path)
        if self.user:
            return self.user.ensure_dir(p, mode)
        p.mkdir(parents=True, exist_ok=True)
        if mode is not None:
            os.chmod(p, int(mode))
        return p

    def _write_text(self, path, text, mode=0o600):
        if self.user:
            return self.user.write_text(path, text, mode)
        return safe_write_text(path, text, mode)

    def _write_bytes(self, path, data, mode=0o600):
        if self.user:
            return self.user.write_bytes(path, data, mode)
        return safe_write_bytes(path, data, mode)

    def _user_env(self):
        if self.user:
            return self.user.env()
        env = os.environ.copy()
        uid = self.home.stat().st_uid if self.home.exists() else os.getuid()
        env['XDG_RUNTIME_DIR'] = f'/run/user/{uid}'
        bus = Path(env['XDG_RUNTIME_DIR']) / 'bus'
        if bus.exists():
            env['DBUS_SESSION_BUS_ADDRESS'] = f'unix:path={bus}'
        env['HOME'] = str(self.home)
        return env

    def _systemctl(self, *args, timeout=20):
        exe = shutil.which('systemctl')
        if not exe:
            return None
        try:
            cmd = [exe, '--user', *args]
            if self.user:
                return self.user.run(cmd, capture_output=True, text=True, timeout=timeout)
            return subprocess.run(
                cmd,
                env=self._user_env(),
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except (OSError, subprocess.TimeoutExpired):
            return None

    def _systemd_ok(self):
        r = self._systemctl('show-environment', timeout=5)
        return bool(r and r.returncode == 0)

    @classmethod
    def _version(cls, binary):
        """Cached because status() is polled and probing spawns a subprocess."""
        try:
            st = os.stat(binary)
            key = (str(binary), st.st_mtime_ns, st.st_size)
        except OSError:
            return ''
        if key not in cls._VERSION_CACHE:
            cls._VERSION_CACHE[key] = cls._probe_version(binary)
        return cls._VERSION_CACHE[key]

    @staticmethod
    def _probe_version(binary):
        try:
            # Managed binaries live in user-writable folders: never execute as root.
            from .user_context import run_user
            out = run_user(
                [str(binary), '--version'], capture_output=True, text=True, timeout=15
            ).stdout
        except (OSError, subprocess.TimeoutExpired):
            return ''
        m = re.search(r'v?(\d+\.\d+(?:\.\d+)?)', out or '')
        return m.group(1) if m else ''

    @staticmethod
    def _major(version):
        try:
            return int(str(version).split('.')[0])
        except ValueError:
            return 0

    @staticmethod
    def _arch_key():
        arch = platform.machine().lower().strip()
        return {'amd64': 'x86_64', 'x64': 'x86_64'}.get(arch, arch)

    @staticmethod
    def _free_port(start=8080, end=8120):
        for port in range(start, end):
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                try:
                    s.bind(('127.0.0.1', port))
                    return port
                except OSError:
                    continue
        raise RuntimeError(tr('Aucun port libre entre 8080 et 8120 pour la WebUI', 'No free port between 8080 and 8120 for the WebUI'))

    @staticmethod
    def _answers(url, timeout=2):
        """Return true when any qBittorrent WebUI answer is received."""
        try:
            req = urllib.request.Request(
                url.rstrip('/') + '/api/v2/app/version', headers={'User-Agent': 'GameDeck'}
            )
            urllib.request.urlopen(req, timeout=timeout).read()
            return True
        except urllib.error.HTTPError as exc:
            return exc.code in (401, 403)
        except Exception:
            return False

    def _managed_cfg(self):
        return self.settings.get().get('qbittorrent') or {}

    def is_managed(self):
        return bool(self._managed_cfg().get('managed'))

    def binary(self):
        """Binary GameDeck runs: managed private copy or distro qbittorrent-nox."""
        if self.managed_bin.is_file() and not self.managed_bin.is_symlink():
            if not self.user or not self.user.file_error(self.managed_bin):
                return self.managed_bin
        sysbin = shutil.which('qbittorrent-nox')
        return Path(sysbin) if sysbin else None
