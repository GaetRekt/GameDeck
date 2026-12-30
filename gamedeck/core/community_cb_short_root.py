"""Short Windows path for the CB bases that stall on a long one; the game's folder is never moved or written.

Black Ops 4 stays on its loading icon after the intro when its folder is long seen from Windows (measured
on a console, same files every time: 124 characters stall, 37 and 64 reach the licence screen, with the
old SteamRIP client as with CB's own). For the CB codes in SHORT, GameDeck hands CB a link it owns,
<tools>/cbr/<12 hex of the pair>, that points at the game's folder (about 56 characters on a console)."""
import os
from pathlib import Path
import re
from .i18n import tr

SHORT={'bo4'}


def alias(tools,pair):
    if not isinstance(pair,str) or not re.fullmatch(r'community-[a-f0-9]{24}',pair):raise ValueError(tr('Paire CB invalide', 'Invalid CB pair'))
    return Path(tools)/'cbr'/pair[len('community-'):][:12]


def apply(tools,pair,selected):
    """The plan CB is configured with: unchanged outside SHORT, else its Windows root is the short link."""
    if not isinstance(selected,dict) or selected.get('code') not in SHORT:return selected
    link=alias(tools,pair)
    return {**selected,'windows_root':'Z:'+str(link).replace('/','\\'),'short_root':str(link)}


def place(tools_fd,tools,pair,selected,child):
    """User side, before CB's configuration is written: (re)points the link; anything else in its place is kept."""
    link=selected.get('short_root')
    if link is None:return
    if link!=str(alias(tools,pair)):raise ValueError(tr('Lien court CB inattendu', 'Unexpected CB short link'))
    target=selected.get('install_root')
    if not isinstance(target,str) or not os.path.isabs(target):raise ValueError(tr('Dossier du jeu invalide', 'Invalid game folder'))
    name=Path(link).name
    with child(tools_fd,'cbr') as fd:
        try:current=os.readlink(name,dir_fd=fd)
        except FileNotFoundError:current=None
        except OSError:raise ValueError(tr('Lien court CB occupé ; contenu préservé', 'CB short link in use; content preserved')) from None
        if current==target:return
        if current is not None:os.unlink(name,dir_fd=fd)
        os.symlink(target,name,dir_fd=fd)


def check(selected):
    """Launch side, read-only: a missing or moved link asks for a reconfiguration instead of a stalled game."""
    link=selected.get('short_root') if isinstance(selected,dict) else None
    if link is None:return
    try:current=os.readlink(link)
    except OSError:current=None
    if current!=selected.get('install_root'):raise ValueError(tr('Lien court CB absent ; reconfigurer cette association', 'CB short link missing; set this association up again'))
