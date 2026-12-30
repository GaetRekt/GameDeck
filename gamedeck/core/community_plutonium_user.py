"""Unprivileged private Plutonium files only; no game writes, shell, network or execution.

One shared client for every base game (one account, one login): ``<tools>/community-plutonium``
holds the Proton prefix; the client lives where its own updater expects it.
"""
import json
import os
from pathlib import Path
import sys
if not __package__:sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from gamedeck.core.i18n import tr
from gamedeck.core import community_plutonium_recipe as recipe,community_plutonium_view as view
from gamedeck.core.community_cb_workspace_user import _child,_path,_json,_write
from gamedeck.core.community_plutonium_asset import verified
from gamedeck.core.user_io import safe_read_bytes

ROOT='community-plutonium'
RECEIPT={'kind':'gamedeck-plutonium-workspace','schema':1}


def prepare_user(tools,selected,artifact=None,refresh=False):
    if os.geteuid()==0:raise ValueError(tr('Préparation Plutonium utilisateur requise', 'User Plutonium preparation required'))
    if not isinstance(selected,dict) or selected.get('path_key') not in {g['path_key'] for g in recipe.GAMES.values()}:raise ValueError(tr('Plan Plutonium invalide', 'Invalid Plutonium plan'))
    root=Path(tools)/ROOT;prefix=root/'prefix'
    parent=os.open(tools,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        if os.fstat(parent).st_uid!=os.geteuid():raise ValueError(tr('Outils non détenus par l’utilisateur', 'Tools not owned by the user'))
        with _child(parent,ROOT) as fd:
            receipt=_path(fd,'receipt.json')
            if receipt.is_symlink():raise ValueError(tr('Reçu Plutonium lié refusé', 'Linked Plutonium receipt refused'))
            if receipt.exists():
                if _json(fd,'receipt.json',4096)!=RECEIPT:raise ValueError(tr('Dossier Plutonium non reconnu ; contenu préservé', 'Plutonium folder not recognised; content preserved'))
            elif os.listdir(fd):raise ValueError(tr('Dossier Plutonium non géré ; contenu préservé', 'Unmanaged Plutonium folder; content preserved'))
            else:_write(fd,'receipt.json',json.dumps(RECEIPT,sort_keys=True).encode(),4096)
            # Every component is opened relative to its held parent, without symlinks.
            names=('prefix',*recipe.CLIENT_SUBDIR.parts);stack=[fd];held=[]
            try:
                for name in names:
                    manager=_child(stack[-1],name);stack.append(manager.__enter__());held.append(manager)
                client=stack[-1]
                config=_path(client,'config.json')
                previous=_json(client,'config.json',1024*1024) if config.exists() or config.is_symlink() else {}
                if not isinstance(previous,dict):raise ValueError(tr('Configuration Plutonium invalide ; fichier préservé', 'Invalid Plutonium configuration; file preserved'))
                if _path(client,recipe.BOOTSTRAPPER['name']).is_symlink():raise ValueError(tr('Client Plutonium lié refusé', 'Linked Plutonium client refused'))
                if artifact is None and not refresh:return {'ok':True,'preflight':True}
                if artifact is not None and not _path(client,recipe.BOOTSTRAPPER['name']).exists():
                    # Later versions are the updater's own: an existing client file is never replaced.
                    raw=safe_read_bytes(artifact,max_bytes=recipe.BOOTSTRAPPER['size']+1)
                    if not verified(raw):raise ValueError(tr('Client Plutonium modifié', 'Plutonium client changed'))
                    _write(client,recipe.BOOTSTRAPPER['name'],raw,recipe.BOOTSTRAPPER['size']+1)
                # A multilingual base the client would refuse is shown through a single-language view of its folder.
                shown,language=view.refresh(fd,root,selected.get('code'),selected['install_root'])
                value=recipe.wine_path(shown)
                if previous.get(selected['path_key'])!=value:
                    data=json.dumps({**previous,selected['path_key']:value},indent=2,ensure_ascii=False).encode('utf-8','backslashreplace')
                    if len(data)>1024*1024:raise ValueError(tr('Configuration Plutonium trop volumineuse ; original préservé', 'Plutonium configuration too large; original preserved'))
                    _write(client,'config.json',data,1024*1024)
            finally:
                for manager in reversed(held):manager.__exit__(None,None,None)
            current=root.lstat();anchor=os.fstat(fd)
            if root.is_symlink() or (current.st_dev,current.st_ino)!=(anchor.st_dev,anchor.st_ino):raise ValueError(tr('Dossier Plutonium déplacé', 'Plutonium folder moved'))
        return {'ok':True,'root':str(root),'prefix':str(prefix),'client':str(recipe.client_dir(prefix)),'ready':recipe.client_ready(prefix),'executed':False,'view_language':language}
    finally:os.close(parent)


def main():
    try:
        raw=sys.stdin.buffer.read(65537)
        if len(raw)>65536:raise ValueError(tr('Demande Plutonium trop volumineuse', 'Plutonium request too large'))
        data=json.loads(raw)
        if not isinstance(data,dict) or set(data)!={'tools','selected','artifact','refresh'}:raise ValueError(tr('Demande Plutonium invalide', 'Invalid Plutonium request'))
        result=prepare_user(data['tools'],data['selected'],data['artifact'],data['refresh'] is True)
    except (ValueError,OSError,RecursionError,TypeError):result={'ok':False,'error':tr('Préparation privée Plutonium refusée ; vérifier les fichiers et leur propriétaire.', 'Private Plutonium preparation refused; check the files and their owner.')}
    print(json.dumps(result))
    return 0 if result['ok'] else 1

if __name__=='__main__':raise SystemExit(main())
