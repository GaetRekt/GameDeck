"""GE-Proton publication: no replacement of existing files, short shutdown barrier."""
import errno
import json
import os
import stat
from pathlib import Path
from .managed_runtime_workspace import directory_fd
from .i18n import tr

def existing_proton(root, release):
    path=Path(root)/release
    try:entry=path.lstat()
    except FileNotFoundError:return None
    if not stat.S_ISDIR(entry.st_mode):raise RuntimeError(tr('Destination GE-Proton non gérée préservée', 'Unmanaged GE-Proton destination preserved'))
    for name in ('proton','compatibilitytool.vdf'):
        p=path/name
        if not p.is_file() or p.is_symlink():raise RuntimeError(tr('Dossier GE-Proton incomplet préservé ; choisir une autre version ou vérifier ce dossier', 'Incomplete GE-Proton folder preserved; choose another version or check this folder'))
    if not os.access(path/'proton',os.X_OK):raise RuntimeError(tr('Lanceur GE-Proton non exécutable préservé', 'Non-executable GE-Proton launcher preserved'))
    return {'ok':True,'already':True,'version':release,'path':str(path)}

def _rename_without_replacement(source, root_fd, name):
    # Linux renameat2 is atomic even when a foreign EMPTY directory appears after
    # the last existence check. Plain rename/replace could silently remove it.
    import ctypes
    libc=ctypes.CDLL(None,use_errno=True)
    try:rename=libc.renameat2
    except AttributeError as exc:raise RuntimeError(tr('Publication atomique GE-Proton indisponible', 'Atomic GE-Proton publishing unavailable')) from exc
    rename.argtypes=[ctypes.c_int,ctypes.c_char_p,ctypes.c_int,ctypes.c_char_p,ctypes.c_uint];rename.restype=ctypes.c_int
    if rename(-100,os.fsencode(source),root_fd,os.fsencode(name),1)!=0:
        error=ctypes.get_errno()
        if error in (errno.EEXIST,errno.ENOTEMPTY):raise RuntimeError(tr('Destination GE-Proton apparue pendant l’installation ; fichiers existants préservés', 'GE-Proton destination appeared during the install; existing files preserved'))
        raise OSError(error,os.strerror(error))

def publish_proton(manager, workspace, stage, root, release, asset_sha, tool='proton-ge'):
    source=stage/release
    if existing_proton(stage,release) is None:raise RuntimeError(tr('Archive GE-Proton incomplète', 'Incomplete GE-Proton archive'))
    workspace.verify();manager._check_running()
    marker=source/'.gamedeck-runtime.json'
    with marker.open('x') as f:json.dump({'tool':tool,'version':release,'asset_sha512':asset_sha},f)
    if manager.user:manager.user.own(source,recursive=True)
    with directory_fd(root,manager.user) as root_fd:
        def unchanged():
            at=root.lstat();held=os.fstat(root_fd)
            if not stat.S_ISDIR(at.st_mode) or (at.st_dev,at.st_ino)!=(held.st_dev,held.st_ino):
                raise RuntimeError(tr('Dossier Steam déplacé ; publication non confirmée', 'Steam folder moved; publishing not confirmed'))
        with manager._commit_lock:
            manager._check_running();workspace.verify();unchanged()
            # The lease serializes GameDeck; RENAME_NOREPLACE also protects another
            # program/user that does not participate in that lease.
            _rename_without_replacement(source,root_fd,release)
            unchanged()
    return {'ok':True,'version':release,'path':str(root/release),'steam_restart_required':True,'managed':True}

def owned(manager, root, release, result):
    """The published tool belongs to the console's user. Seen on a console: GE-Proton10-34,
    installed by the backend, was left to root — the ownership was given while the folder still sat in the backend's
    own work folder, where it is refused — and the user could neither remove nor update it. Given again here, in the
    user's `compatibilitytools.d`; a tool GameDeck did not install (no marker of its own) is never touched."""
    path=Path(root)/release
    try:
        if manager.user and result.get('ok') and (path/'.gamedeck-runtime.json').is_file() and not path.is_symlink():manager.user.own(path,recursive=True)
    except Exception:pass
    return result
