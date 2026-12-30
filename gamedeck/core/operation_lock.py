"""Small cross-instance advisory lock for destructive background operations.

Decky can recreate a plugin backend while a daemon worker from the previous
instance is still unwinding.  Thread locks are instance-local, so dependency
installers use this file lease as a second line of defence against two workers
modifying the same tool tree concurrently.
"""
from __future__ import annotations

import errno
import fcntl
import os
import stat
import time
from pathlib import Path
from .i18n import tr


class OperationLock:
    def __init__(self, fd: int, path: Path):
        self.fd = fd
        self.path = Path(path)
        self._closed = False

    @classmethod
    def try_acquire(cls, path, *, metadata: str = ''):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        flags = os.O_RDWR | os.O_CREAT | getattr(os, 'O_CLOEXEC', 0) | getattr(os, 'O_NOFOLLOW', 0)
        try:
            fd = os.open(path, flags, 0o600)
        except OSError as exc:
            raise RuntimeError(tr(f'Verrou opérationnel inaccessible : {path}: {exc}', f'Operation lock unreachable: {path}: {exc}')) from exc
        try:
            mode = os.fstat(fd).st_mode
            if not stat.S_ISREG(mode):
                raise RuntimeError(tr(f'Verrou opérationnel non régulier : {path}', f'Operation lock is not a regular file: {path}'))
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                if exc.errno in (errno.EACCES, errno.EAGAIN):
                    os.close(fd)
                    return None
                raise
            # A lock root makes in the Decky user's folders (qBittorrent's « .install.lock »,
            # tools/.*.lock) is his, as the folder it is in — it was root's, and the next operation run as him failed on it
            from .atomic_io import take_folder_owner
            take_folder_owner(path, fd)
            payload = f'pid={os.getpid()} ts={int(time.time())} {metadata}'.strip() + '\n'
            os.ftruncate(fd, 0)
            os.lseek(fd, 0, os.SEEK_SET)
            os.write(fd, payload.encode('utf-8', 'replace')[:512])
            os.fsync(fd)
            return cls(fd, path)
        except Exception:
            try: os.close(fd)
            except OSError: pass
            raise

    def release(self):
        if self._closed:
            return
        self._closed = True
        try:
            fcntl.flock(self.fd, fcntl.LOCK_UN)
        finally:
            try: os.close(self.fd)
            except OSError: pass

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self.release()
