"""Pinned Plutonium bootstrapper in private user storage; never executes the Windows binary."""
import hashlib,json,os,stat
from pathlib import Path
from .community_cb_asset import _replace
from .community_plutonium_recipe import BOOTSTRAPPER
from .managed_runtime_tree import tool_lease,ensure_dir
from .managed_runtime_workspace import Workspace,directory_fd
from .user_io import safe_read_bytes
from .i18n import tr

STORE='community-plutonium-bootstrapper'


def verified(raw):
    return len(raw)==BOOTSTRAPPER['size'] and raw.startswith(b'MZ') and hashlib.sha256(raw).hexdigest()==BOOTSTRAPPER['sha256']


def acquire(manager):
    with tool_lease(manager,STORE):
        root=manager.tools/STORE;ensure_dir(manager,root)
        with directory_fd(root,manager.user) as fd:
            anchored=Path('/proc/self/fd')/str(fd);binary=anchored/BOOTSTRAPPER['name']
            receipt=anchored/'receipt.json';expected={'kind':'gamedeck-plutonium-bootstrapper','sha256':BOOTSTRAPPER['sha256']}
            if binary.is_symlink() or receipt.is_symlink():raise RuntimeError(tr('Client Plutonium lié refusé', 'Linked Plutonium client refused'))
            if binary.exists():
                try:raw=safe_read_bytes(binary,ctx=manager.user,max_bytes=BOOTSTRAPPER['size']+1)
                except ValueError:raw=b''
                if verified(raw):
                    manager._check_running();return {'ok':True,'already':True,'path':str(root/BOOTSTRAPPER['name'])}
                try:owned=json.loads(safe_read_bytes(receipt,ctx=manager.user,max_bytes=2048))==expected
                except (ValueError,OSError):owned=False
                if not owned:raise RuntimeError(tr('Client Plutonium existant non géré préservé', 'Existing unmanaged Plutonium client preserved'))
            with Workspace(manager.tools,'.community-plutonium-') as work:
                archive=work.path/'client.exe'
                manager._download_https(BOOTSTRAPPER['url'],archive,timeout=60,max_bytes=BOOTSTRAPPER['size'])
                raw=archive.read_bytes()
                if not verified(raw):raise RuntimeError(tr('Intégrité du client Plutonium non vérifiée', 'Plutonium client integrity not verified'))
                work.verify()
                with manager._commit_lock:
                    manager._check_running();current=root.lstat();held=os.fstat(fd)
                    if not stat.S_ISDIR(current.st_mode) or (current.st_dev,current.st_ino)!=(held.st_dev,held.st_ino):
                        raise RuntimeError(tr('Dossier du client Plutonium déplacé', 'Plutonium client folder moved'))
                    _replace(fd,BOOTSTRAPPER['name'],raw,manager.user)
                    _replace(fd,'receipt.json',json.dumps(expected,sort_keys=True).encode(),manager.user)
            return {'ok':True,'already':False,'path':str(root/BOOTSTRAPPER['name'])}
