"""Secondary drives Steam already uses.

Mounts outside /mnt, /media and /run/media (CachyOS ``/data``, ``/games``, a btrfs subvolume
mounted by fstab…) were never suggested. Steam's own ``libraryfolders.vdf`` lists every
library the user created, on any drive: the drive holding such a library is offered as
``<mount>/Games``, exactly like a microSD. Read-only, no root, never touches Steam files.
"""
import os
import re
from pathlib import Path

_VDF_NAMES = ('.local/share/Steam/steamapps/libraryfolders.vdf', '.steam/steam/steamapps/libraryfolders.vdf',
              '.steam/root/steamapps/libraryfolders.vdf', '.var/app/com.valvesoftware.Steam/.local/share/Steam/steamapps/libraryfolders.vdf')
_PATH_RE = re.compile(r'"path"\s+"((?:[^"\\]|\\.)*)"', re.I)


def steam_library_paths(home):
    out = []
    for name in _VDF_NAMES:
        try:
            text = (Path(home) / name).read_text(encoding='utf-8', errors='replace')
        except OSError:
            continue
        for raw in _PATH_RE.findall(text):
            p = raw.replace('\\\\', '\\')
            if p.startswith('/') and p not in out:
                out.append(p)
    return out


def _mount_point(path):
    p = Path(path)
    while str(p) != '/' and not os.path.ismount(p):
        p = p.parent
    return p


def steam_library_mounts(home):
    """Mount points of Steam libraries that live outside the mount containing ``home``.

    Comparing ``st_dev`` is not sufficient on btrfs: two separately mounted subvolumes can
    legitimately report the same device id.  What matters for GameDeck is whether Steam's
    library lives on a distinct mount point, because that is a stable install target even
    when it shares the same underlying filesystem/device with the home directory.
    """
    try:
        home_mount = _mount_point(os.path.realpath(home))
    except OSError:
        return []
    out = []
    for lib in steam_library_paths(home):
        try:
            if not os.path.isdir(lib):
                continue
            m = _mount_point(os.path.realpath(lib))
        except OSError:
            continue
        if str(m) != '/' and m != home_mount and m not in out:
            out.append(m)
    return out
