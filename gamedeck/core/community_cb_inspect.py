"""Read-only validation of an owned private CB workspace; no mkdir or client execution."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import stat
from . import community_cb_config as cfg
from . import community_cb_runtime_receipt as runtime
from .runtime_metrics import span
from .i18n import tr


@contextmanager
def _directory(parent,name,uid):
    fd=os.open(name,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC,dir_fd=parent)
    try:
        if os.fstat(fd).st_uid!=uid:raise ValueError(tr('Dossier CB non détenu par l’utilisateur', 'CB folder not owned by the user'))
        yield fd
    finally:os.close(fd)


def _read(fd,name,limit,uid):
    handle=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC,dir_fd=fd)
    try:
        info=os.fstat(handle)
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=uid or info.st_size>limit:raise ValueError(tr('Fichier CB invalide', 'Invalid CB file'))
        with os.fdopen(handle,'rb') as stream:
            handle=None;raw=stream.read(limit+1)
        if len(raw)>limit:raise ValueError(tr('Fichier CB trop volumineux', 'CB file too large'))
        return raw
    finally:
        if handle is not None:os.close(handle)


def inspect(tools,pair,selected,uid,*,verify_runtime=True,check=lambda:None):
    if not isinstance(pair,str) or not re.fullmatch(r'community-[a-f0-9]{24}',pair):raise ValueError(tr('Paire CB invalide', 'Invalid CB pair'))
    if type(uid) is not int or uid<=0:raise ValueError(tr('Utilisateur CB invalide', 'Invalid CB user'))
    # Validate the static local plan before opening a workspace. No remote executable args.
    check()
    expected_config=cfg.configuration({},selected)
    root=Path(tools)/'community-cb-associations'/pair
    fd=os.open(tools,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        if os.fstat(fd).st_uid!=uid:raise ValueError(tr('Outils CB non détenus par l’utilisateur', 'CB tools not owned by the user'))
        with _directory(fd,'community-cb-associations',uid) as parent,_directory(parent,pair,uid) as client:
            expected={'kind':'gamedeck-cb-workspace','schema':1,'pair_id':pair,'version':cfg.VERSION,'sha256':cfg.ASSET_SHA256}
            if json.loads(_read(client,'receipt.json',4096,uid))!=expected:raise ValueError(tr('Association CB non reconnue', 'CB association not recognised'))
            raw=_read(client,'cb-launcher.exe',cfg.ASSET_SIZE+1,uid)
            if len(raw)!=cfg.ASSET_SIZE or hashlib.sha256(raw).hexdigest()!=cfg.ASSET_SHA256:raise ValueError(tr('Client CB modifié', 'CB client changed'))
            with _directory(client,'cbservers',uid) as data,_directory(data,'user',uid) as user:
                properties=json.loads(_read(user,'properties.json',128*1024,uid))
                if not isinstance(properties,dict):raise ValueError(tr('Configuration CB invalide', 'Invalid CB configuration'))
                mode_key=selected['property_key']+'-game-mode'
                if properties.get(mode_key) not in {row[2] for row in cfg.modes(selected.get('code'))}:raise ValueError(tr('Mode CB inconnu', 'Unknown CB mode'))
                if any(properties.get(k)!=v for k,v in expected_config.items() if k!=mode_key):raise ValueError(tr('Configuration CB modifiée ; reconfigurer l’association', 'CB configuration changed; set the association up again'))
            current=root.lstat();held=os.fstat(client)
            if root.is_symlink() or (current.st_dev,current.st_ino)!=(held.st_dev,held.st_ino):raise ValueError(tr('Espace CB déplacé', 'CB space moved'))
        if verify_runtime:
            with span('community.cb.runtime.validate',memory=True):runtime.inspect(tools,pair,uid,verify=True,check=check)
        else:
            with span('community.cb.runtime.stat'):runtime.inspect(tools,pair,uid,verify=False,check=check)
        return {'root':str(root),'executable':str(root/'cb-launcher.exe'),'prefix':str(root/'prefix'),'client_version':cfg.VERSION}
    finally:os.close(fd)
