"""Distro-aware path policy helpers (SteamOS, Bazzite/Fedora Atomic, CachyOS)."""
import os
from pathlib import Path

# Fedora Atomic / Bazzite / Silverblue: /home -> /var/home and /mnt -> /var/mnt are
# symlinks. realpath() lands under /var, which the system-prefix rule used to refuse: every
# adopted game, in-place update target and move destination was a « dossier système ».
_ATOMIC_ALIASES=(('/var/home','/home'),('/var/mnt','/mnt'),('/var/roothome','/root'))
_MOUNT_CONTAINERS=('/mnt','/media','/run/media')


def _canonical(p):
    s=str(p)
    for real,alias in _ATOMIC_ALIASES:
        if s==real or s.startswith(real+'/'):return Path(alias+s[len(real):])
    return Path(s)


def _real_for(canonical):
    """Filesystem path for an ismount() probe (the alias may only exist as /var/...)."""
    s=str(canonical)
    for real,alias in _ATOMIC_ALIASES:
        if s==alias or s.startswith(alias+'/'):
            cand=real+s[len(alias):]
            if os.path.exists(cand):return cand
    return s


def _mount_root_reason(p):
    """'' when ``p`` is inside a mounted volume; a reason when it IS a mount point/container."""
    s=str(p);parts=p.parts
    container=next((c for c in _MOUNT_CONTAINERS if s==c or s.startswith(c+'/')),None)
    if container is None:return ''
    if s==container:return 'point de montage'
    try:
        if os.path.ismount(_real_for(p)):return 'point de montage'
        # A proper ancestor below the container is a real mount: p is a folder ON a disk.
        anc=p.parent
        while str(anc)!=container and len(anc.parts)>len(Path(container).parts):
            if os.path.ismount(_real_for(anc)):return ''
            anc=anc.parent
    except OSError:
        pass
    # Not mounted here (tests, unplugged disk): conservative depth rule as before.
    if container=='/mnt' and len(parts)<=3:return 'point de montage'
    if container=='/media' and len(parts)<=4:return 'point de montage'
    if container=='/run/media' and len(parts)<=5:return 'point de montage'
    return ''
