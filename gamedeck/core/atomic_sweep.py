"""Startup removal of temporary files orphaned by an interrupted atomic write.

``atomic_io`` removes its temporary file on every error path, but a process killed
mid-write (SIGKILL, power loss) leaves ``.<name>.<random>.tmp`` behind for ever: 13 files,
408 MB on a console. Only regular files with exactly that name shape,
directly inside the internal state directory and older than a day, are removed.
"""
import os
import re
import stat
import time

from .atomic_io import _open_parent

STALE_AFTER_S = 24 * 3600
_TEMP = re.compile(r'\.[A-Za-z0-9][A-Za-z0-9._-]{0,120}\.(?:[0-9a-f]{24}|[a-z0-9_]{8})\.tmp')


def sweep_stale_temps(directory, logs=None, now=None):
    """Best effort: never raises, never follows a symlink, never leaves the directory."""
    removed = freed = 0
    try:
        now = time.time() if now is None else now
        dfd = _open_parent(directory)
        try:
            for name in os.listdir(dfd):
                if not _TEMP.fullmatch(name):
                    continue
                try:
                    info = os.stat(name, dir_fd=dfd, follow_symlinks=False)
                    if not stat.S_ISREG(info.st_mode) or now - info.st_mtime < STALE_AFTER_S:
                        continue
                    os.unlink(name, dir_fd=dfd)
                    removed += 1; freed += info.st_size
                except OSError:
                    continue
        finally:
            os.close(dfd)
        if removed and logs is not None:
            logs.add('info', f'temporaires orphelins supprimés : {removed} fichier(s), {freed} octets')
    except Exception:
        pass
    return {'removed': removed, 'bytes': freed}
