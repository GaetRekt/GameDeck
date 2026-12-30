"""Pinned CB asset acquisition in private user storage; never executes the Windows binary."""
import hashlib,json,os,stat,uuid
from pathlib import Path
from . import community_cb_config as cfg
from .managed_runtime_tree import tool_lease,ensure_dir
from .managed_runtime_workspace import Workspace,directory_fd
from .user_io import safe_read_bytes
from .i18n import tr


def _replace(fd,name,data,user):
    temp='.'+name+'.'+uuid.uuid4().hex+'.tmp'
    handle=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=fd)
    try:
        with os.fdopen(handle,'wb') as out:
            out.write(data);out.flush();os.fsync(out.fileno())
            if user and user.privileged:os.fchown(out.fileno(),user.uid,user.gid)
        os.replace(temp,name,src_dir_fd=fd,dst_dir_fd=fd)
    finally:
        try:os.unlink(temp,dir_fd=fd)
        except FileNotFoundError:pass


def acquire(manager):
    with tool_lease(manager,'community-cb-client'):
        root=manager.tools/'community-cb-client'/cfg.VERSION;ensure_dir(manager,root)
        with directory_fd(root,manager.user) as fd:
            anchored=Path('/proc/self/fd')/str(fd);binary=anchored/'cb-launcher.exe'
            receipt=anchored/'receipt.json';expected={'kind':'gamedeck-cb-client','version':cfg.VERSION,'sha256':cfg.ASSET_SHA256}
            if binary.is_symlink() or receipt.is_symlink():raise RuntimeError(tr('Client CB lié refusé', 'Linked CB client refused'))
            if binary.exists():
                try:raw=safe_read_bytes(binary,ctx=manager.user,max_bytes=cfg.ASSET_SIZE+1)
                except ValueError:raw=b''
                if len(raw)==cfg.ASSET_SIZE and hashlib.sha256(raw).hexdigest()==cfg.ASSET_SHA256:
                    manager._check_running();return {'ok':True,'already':True,'path':str(root/'cb-launcher.exe'),'version':cfg.VERSION}
                try:owned=json.loads(safe_read_bytes(receipt,ctx=manager.user,max_bytes=2048))==expected
                except (ValueError,OSError):owned=False
                if not owned:raise RuntimeError(tr('Client CB existant non géré préservé', 'Existing unmanaged CB client preserved'))
            with Workspace(manager.tools,'.community-cb-') as work:
                archive=work.path/'client.exe'
                manager._download_https(cfg.ASSET_URL,archive,timeout=45,max_bytes=cfg.ASSET_SIZE)
                raw=archive.read_bytes()
                if len(raw)!=cfg.ASSET_SIZE or not raw.startswith(b'MZ') or hashlib.sha256(raw).hexdigest()!=cfg.ASSET_SHA256:
                    raise RuntimeError(tr('Intégrité du client CB non vérifiée', 'CB client integrity not verified'))
                work.verify()
                with manager._commit_lock:
                    manager._check_running();current=root.lstat();held=os.fstat(fd)
                    if not stat.S_ISDIR(current.st_mode) or (current.st_dev,current.st_ino)!=(held.st_dev,held.st_ino):
                        raise RuntimeError(tr('Dossier du client CB déplacé', 'CB client folder moved'))
                    _replace(fd,'cb-launcher.exe',raw,manager.user)
                    _replace(fd,'receipt.json',json.dumps(expected,sort_keys=True).encode(),manager.user)
            return {'ok':True,'already':False,'path':str(root/'cb-launcher.exe'),'version':cfg.VERSION}
