"""Mount-aware destructive helpers for transactional game moves."""
from __future__ import annotations

import os
import shutil
from pathlib import Path


class MoveVolumeOffline(RuntimeError):
    pass


def require_online(storage, *paths):
    if storage is None:
        return
    missing = [str(Path(p)) for p in paths if not storage.external_path_available(p)]
    if missing:
        raise MoveVolumeOffline('Volume externe indisponible : ' + ', '.join(missing))


def remove_tree(storage, path, *, ignore_errors=False):
    """Remove a tree through an anchored parent fd after a second mount check.

    A removable mount can vanish after an earlier availability check while leaving the
    mountpoint directory behind on ``/``.  Anchoring the parent directory means that a
    later lazy unmount cannot retarget this deletion onto the root filesystem.
    """
    path = Path(path)
    try:
        require_online(storage, path)
        flags = os.O_RDONLY | getattr(os, 'O_DIRECTORY', 0) | getattr(os, 'O_CLOEXEC', 0) | getattr(os, 'O_NOFOLLOW', 0)
        fd = os.open(path.parent, flags)
        try:
            require_online(storage, path)
            shutil.rmtree(path.name, dir_fd=fd)
        finally:
            os.close(fd)
        return True
    except FileNotFoundError:
        return True
    except Exception:
        if ignore_errors:
            return False
        raise
