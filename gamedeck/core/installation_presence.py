"""Cheap, side-effect-free installation presence classification.

The catalogue/library record is durable, but files can disappear independently when a
user removes a folder or when a removable SSD is simply not mounted. Those two cases
must not be conflated: an offline drive is not an uninstall.
"""
from pathlib import Path
import re
import time

EXTERNAL_PREFIXES=('/run/media/','/media/','/mnt/','/var/mnt/')
_SKIP_FS={"proc","sysfs","tmpfs","devtmpfs","devpts","cgroup","cgroup2","overlay","squashfs","tracefs","debugfs","securityfs","pstore","mqueue","hugetlbfs","configfs","fusectl","efivarfs"}

def _decode_mount_path(value):
    return re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1),8)), str(value))

def _mount_table():
    rows=[]
    try:
        for line in Path('/proc/mounts').read_text(errors='ignore').splitlines():
            bits=line.split()
            if len(bits)<3 or bits[2] in _SKIP_FS:continue
            rows.append((Path(_decode_mount_path(bits[1])),bits[2],_decode_mount_path(bits[0])))
    except OSError:pass
    return rows

def _external_mount_root(path):
    p=Path(str(path or '')).expanduser();parts=p.parts
    try:
        if len(parts)>=5 and parts[:3]==('/', 'run', 'media'):return Path(*parts[:5])
        if len(parts)>=4 and parts[:2]==('/', 'media'):return Path(*parts[:4])
        if len(parts)>=3 and parts[:2]==('/', 'mnt'):return Path(*parts[:3])
        # Fedora Atomic (Bazzite/Silverblue): /mnt -> /var/mnt, /proc/mounts lists the real path.
        if len(parts)>=4 and parts[:3]==('/', 'var', 'mnt'):return Path(*parts[:4])
    except Exception:pass
    return None

def _active_external_mount(path,table=None):
    """True only when *path* is actually backed by an external mount.

    The directory may exist on ``/`` after unmount, so existence alone is unsafe.
    """
    p=Path(str(path or '')).expanduser()
    try:p=p.resolve(strict=False)
    except OSError:pass
    best=None;best_len=-1
    for row in (_mount_table() if table is None else table):
        try:mount=Path(row[0]).resolve(strict=False);p.relative_to(mount)
        except (OSError,ValueError):continue
        if len(str(mount))>best_len:best=mount;best_len=len(str(mount))
    return bool(best and str(best).startswith(EXTERNAL_PREFIXES))

def external_path_available(path,home=None,table=None):
    """True unless an external-looking path currently lacks its real backing mount.

    ``table`` lets batch callers reuse one /proc/mounts snapshot."""
    if not path:return True
    p=Path(str(path)).expanduser()
    if _external_mount_root(p) is None:return True
    if home:
        try:
            rp=p.resolve(strict=False);rh=Path(home).resolve(strict=False)
            if rp==rh or rh in rp.parents:return True
        except OSError:pass
    return _active_external_mount(p,table)

def installation_presence(game,now=None,home=None,mount_table=None):
    """Return a stable presence projection without deleting any durable record."""
    game=dict(game or {});now=int(now or time.time())
    install_dir=Path(str(game.get('install_dir') or '')).expanduser() if game.get('install_dir') else None
    executable=Path(str(game.get('executable') or '')).expanduser() if game.get('executable') else None

    if game.get('flatpak_app_id'):
        return {'installation_state':'delegated','install_present':True,'install_checked_at':now}

    probe=install_dir or executable
    mount=_external_mount_root(probe) if probe else None
    # A custom Decky home can itself legitimately live below /mnt. Keep this aligned
    # with StorageService.external_path_available() so the same installation cannot be
    # simultaneously "online" in the drive picker and "offline" in the library.
    inside_home=False
    if probe and home:
        try:
            rp=Path(probe).resolve(strict=False);rh=Path(home).resolve(strict=False)
            inside_home=rp==rh or rh in rp.parents
        except OSError:pass
    # Check mount reality *before* stat'ing the game path. A stale /mnt/<disk>/Games
    # directory on the root filesystem must never masquerade as the removable SSD.
    if mount is not None and not inside_home and not external_path_available(probe,home,mount_table):
        return {'installation_state':'offline','install_present':False,'install_checked_at':now,
                'missing_since':int(game.get('missing_since') or 0),'storage_mount':str(mount)}

    dir_ok=bool(install_dir and install_dir.is_dir());exe_ok=bool(executable and executable.is_file())
    if dir_ok and (exe_ok or not executable):
        return {'installation_state':'present','install_present':True,'install_checked_at':now,'missing_since':0}
    if dir_ok:
        return {'installation_state':'degraded','install_present':True,'install_checked_at':now,
                'missing_since':int(game.get('missing_since') or 0)}
    if install_dir or executable:
        missing_since=int(game.get('missing_since') or now)
        return {'installation_state':'missing','install_present':False,'install_checked_at':now,'missing_since':missing_since}
    return {'installation_state':'unknown','install_present':None,'install_checked_at':now,
            'missing_since':int(game.get('missing_since') or 0)}


def files_gone(game):
    """The library has the game, and its files are no longer where they were (never an unplugged drive): the Catalogue does not
    say it is installed, its page offers the repair."""
    return isinstance(game,dict) and str(game.get('installation_state') or '')=='missing'


_RECHECK_STATES={'offline','missing','degraded','unknown'}

def refresh_recorded_presence(library,lib):
    """re-validate one library game recorded as not present, when its page asks.

    Presence used to be refreshed only by the startup/resume self-heal. A removable drive
    mounted after Decky started (or a folder restored by hand) kept the game « Stockage
    hors ligne » / « Installation introuvable » until the next resume. Only non-present
    states are re-checked (a few stats), and the library is written only on a real change.
    """
    if not lib or str(lib.get('installation_state') or '') not in _RECHECK_STATES:return lib
    try:
        patch=installation_presence(lib,home=getattr(library,'home',None))
        if not any(lib.get(k)!=v for k,v in patch.items() if k!='install_checked_at'):return lib
        merged=library.merge(lib.get('id'),patch)
        return (merged or {}).get('game') or {**lib,**patch}
    except Exception:
        return lib
