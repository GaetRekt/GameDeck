"""Root-aware execution and filesystem helpers for GameDeck.

GameDeck may run as a privileged Decky plugin so it can update its own
root-owned plugin directory. User-facing programs and files must still execute
and be created as the Decky user (``DECKY_USER_HOME``), never as root.
"""
from __future__ import annotations

import os
import pwd
import subprocess
from pathlib import Path


# System trees a root backend must never read or write on the user's behalf.
SYSTEM_PREFIXES = (
    '/etc', '/usr', '/bin', '/sbin', '/lib', '/lib32', '/lib64', '/boot', '/root',
    '/proc', '/sys', '/dev', '/opt', '/srv', '/tmp', '/var/tmp', '/snap', '/nix', '/app'
)
_ACTIVE = None


def active():
    """The UserContext of the running backend (None in tests/tools without one)."""
    return _ACTIVE


def run_user(cmd, **kwargs):
    """subprocess.run() as the Decky user when the backend is root, plain run otherwise."""
    ctx = _ACTIVE
    if ctx is not None and ctx.privileged:
        return ctx.run(cmd, **kwargs)
    return subprocess.run(cmd, **kwargs)


def _open_parent(path: Path):
    from .user_io import _open_parent as _impl
    return _impl(Path(path))

def _safe_atomic_write(path, payload: bytes, mode=0o644):
    from .user_io import safe_atomic_write
    return safe_atomic_write(path, payload, mode, ctx=_ACTIVE)

def safe_write_text(path, text, mode=0o644, *, names=False):
    """``names``: the text names files (a script, a configuration) and must carry them as they are on the disk. Else a
    name in an older encoding is written as an escape JSON reads back — never an exception (see core/textsafe.py)."""
    from .textsafe import path_bytes
    _safe_atomic_write(path, path_bytes(text) if names else str(text).encode('utf-8', 'backslashreplace'), mode)

def safe_write_bytes(path, data, mode=0o600):
    _safe_atomic_write(path, bytes(data), mode)

def safe_copy_file(source, path, mode=0o600):
    from .user_io import safe_copy_file as _copy
    return _copy(source, path, mode, ctx=_ACTIVE)

def safe_open_binary(path, *, append=False, mode=0o600):
    from .user_io import safe_open_binary as _open
    return _open(path, append=append, mode=mode, ctx=_ACTIVE)


from .user_exec import UserExecMixin
from .user_paths import UserPathMixin


class UserContext(UserExecMixin, UserPathMixin):
    SYSTEM_PREFIXES = SYSTEM_PREFIXES

    def __init__(self, home):
        self.home = Path(home).resolve()
        try:
            st = self.home.stat()
            self.uid, self.gid = int(st.st_uid), int(st.st_gid)
        except OSError:
            self.uid, self.gid = os.getuid(), os.getgid()
        try:
            self.user = pwd.getpwuid(self.uid).pw_name
        except Exception:
            self.user = str(os.environ.get('DECKY_USER') or os.environ.get('USER') or 'deck')
        self.runtime = Path(f'/run/user/{self.uid}')

    def activate(self):
        """Make this the process-wide context (done once by GameDeckApp)."""
        global _ACTIVE
        _ACTIVE = self
        return self

    @property
    def privileged(self):
        return os.geteuid() == 0 and self.uid != 0

    def write_text(self, path, text, mode=0o644, *, names=False):
        safe_write_text(path, text, mode, names=names)

    def write_bytes(self, path, data, mode=0o600):
        safe_write_bytes(path, data, mode)

    def copy_file(self, source, path, mode=0o600):
        safe_copy_file(source, path, mode)

    def open_binary(self, path, *, append=False, mode=0o600):
        return safe_open_binary(path, append=append, mode=mode)

    def open_read_binary(self, path, *, max_bytes=None):
        from .user_io import safe_open_read_binary
        return safe_open_read_binary(path, ctx=self, max_bytes=max_bytes)

    def read_bytes(self, path, *, max_bytes=None):
        from .user_io import safe_read_bytes
        return safe_read_bytes(path, ctx=self, max_bytes=max_bytes)

    def read_text(self, path, *, max_bytes=None, encoding='utf-8', errors='strict'):
        from .user_io import safe_read_text
        return safe_read_text(path, ctx=self, max_bytes=max_bytes, encoding=encoding, errors=errors)
