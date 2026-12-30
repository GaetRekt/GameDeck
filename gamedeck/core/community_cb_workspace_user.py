"""Unprivileged private CB files only; no game writes, shell, network or execution."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import sys
if not __package__:sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from gamedeck.core.i18n import tr
from gamedeck.core import community_cb_config as cfg
from gamedeck.core.community_cb_asset import _replace
from gamedeck.core.community_cb_short_root import place
from gamedeck.core.community_cb_client_dll import retire_old_client
from gamedeck.core.user_io import safe_read_bytes


@contextmanager
def _child(parent,name):
    try:os.mkdir(name,0o700,dir_fd=parent)
    except FileExistsError:pass
    fd=os.open(name,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC,dir_fd=parent)
    try:
        if os.fstat(fd).st_uid!=os.geteuid():raise ValueError(tr('Dossier CB non détenu par l’utilisateur', 'CB folder not owned by the user'))
        yield fd
    finally:os.close(fd)


def _path(fd,name):return Path('/proc/self/fd')/str(fd)/name


def _json(fd,name,limit):
    try:return json.loads(safe_read_bytes(_path(fd,name),max_bytes=limit))
    except (ValueError,RecursionError,OSError):
        raise ValueError(tr('Configuration CB illisible ou liée ; fichier préservé', 'CB configuration unreadable or linked; file preserved')) from None


def _write(fd,name,data,limit):
    path=_path(fd,name)
    if path.is_symlink():raise ValueError(tr('Fichier CB lié refusé ; original préservé', 'Linked CB file refused; original preserved'))
    try:old=safe_read_bytes(path,max_bytes=limit)
    except FileNotFoundError:old=None
    except ValueError:old=None  # Only known managed destinations reach this writer.
    if old!=data:_replace(fd,name,data,None)


def prepare_user(tools,pair,selected,artifact=None):
    if os.geteuid()==0:raise ValueError(tr('Préparation CB utilisateur requise', 'User CB preparation required'))
    if not isinstance(pair,str) or not re.fullmatch(r'community-[a-f0-9]{24}',pair):raise ValueError(tr('Paire CB invalide', 'Invalid CB pair'))
    if not isinstance(selected,dict):raise ValueError(tr('Plan CB invalide', 'Invalid CB plan'))
    root=Path(tools)/'community-cb-associations'/pair
    parent=os.open(tools,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        if os.fstat(parent).st_uid!=os.geteuid():raise ValueError(tr('Outils non détenus par l’utilisateur', 'Tools not owned by the user'))
        with _child(parent,'community-cb-associations') as clients,_child(clients,pair) as fd:
            expected={'kind':'gamedeck-cb-workspace','schema':1,'pair_id':pair,'version':cfg.VERSION,'sha256':cfg.ASSET_SHA256}
            receipt=_path(fd,'receipt.json')
            if receipt.is_symlink():raise ValueError(tr('Reçu CB lié refusé', 'Linked CB receipt refused'))
            if receipt.exists():
                if _json(fd,'receipt.json',4096)!=expected:raise ValueError(tr('Dossier CB non reconnu ; contenu préservé', 'CB folder not recognised; content preserved'))
            elif os.listdir(fd):raise ValueError(tr('Dossier CB non géré ; contenu préservé', 'Unmanaged CB folder; content preserved'))
            else:_write(fd,'receipt.json',json.dumps(expected,sort_keys=True).encode(),4096)
            # Every component is opened relative to its held parent, without symlinks.
            with _child(fd,'cbservers') as data,_child(data,'user') as user:
                properties=_path(user,'properties.json')
                previous=_json(user,'properties.json',128*1024) if properties.exists() or properties.is_symlink() else {}
                config=json.dumps(cfg.configuration(previous,selected),sort_keys=True).encode()
                if len(config)>128*1024:raise ValueError(tr('Configuration CB trop volumineuse ; original préservé', 'CB configuration too large; original preserved'))
                if _path(fd,'cb-launcher.exe').is_symlink():raise ValueError(tr('Client CB lié refusé', 'Linked CB client refused'))
                if artifact is None:return {'ok':True,'preflight':True}
                raw=safe_read_bytes(artifact,max_bytes=cfg.ASSET_SIZE+1)
                if len(raw)!=cfg.ASSET_SIZE or hashlib.sha256(raw).hexdigest()!=cfg.ASSET_SHA256:raise ValueError(tr('Client CB modifié', 'CB client changed'))
                _write(fd,'cb-launcher.exe',raw,cfg.ASSET_SIZE+1)
                place(parent,tools,pair,selected,_child)  # The short link exists before CB is pointed at it
                retire_old_client(selected)  # Black Ops 4's old Project BO4 client set aside, renamed
                _write(user,'properties.json',config,128*1024)
                # A renamed/replaced path must never become a confirmed association.
                current=root.lstat();held=os.fstat(fd)
                if root.is_symlink() or (current.st_dev,current.st_ino)!=(held.st_dev,held.st_ino):raise ValueError(tr('Dossier CB déplacé', 'CB folder moved'))
        return {'ok':True,'root':str(root),'executable':str(root/'cb-launcher.exe'),'prefix':str(root/'prefix'),'client_version':cfg.VERSION,'executed':False}
    finally:os.close(parent)


def main():
    try:
        raw=sys.stdin.buffer.read(65537)
        if len(raw)>65536:raise ValueError(tr('Demande CB trop volumineuse', 'CB request too large'))
        data=json.loads(raw)
        if not isinstance(data,dict) or set(data)!={'tools','pair','selected','artifact'}:raise ValueError(tr('Demande CB invalide', 'Invalid CB request'))
        result=prepare_user(data['tools'],data['pair'],data['selected'],data['artifact'])
    except (ValueError,OSError,RecursionError,TypeError):result={'ok':False,'error':tr('Préparation privée CB refusée ; vérifier les fichiers et leur propriétaire.', 'Private CB preparation refused; check the files and their owner.')}
    print(json.dumps(result))
    return 0 if result['ok'] else 1

if __name__=='__main__':raise SystemExit(main())
