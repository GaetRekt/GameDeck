"""The edition a source really delivered, said on the game.

Star Wars: Empire at War Gold Pack from a « SteamRIP » source installed the GOG edition (``goggame-*.info``, no Steam
API): its multiplayer is not the Steam edition's. Mount & Blade: Warband from an « Online-Fix » source was the Microsoft
Store build (``MicrosoftGame.Config``, ``appxmanifest.xml``), not said because its fix was not among its files.

Read once, when the game is registered: a bounded walk of its folder (no symlink). ``'gog'`` for a GOG build without a
Steam API library nor an Online-Fix file; ``'microsoft-store'`` for what store_edition.marked calls a Store build; ''
otherwise. The game row keeps it as ``delivered_edition``; the catalogue and the end of the install say it.
"""
import os
from pathlib import Path

from .store_edition import STEAM_OR_FIX, marked

WALK_FOLDERS = 4000
GOG = 'gog'
STORE = 'microsoft-store'


def edition(folder, limit=WALK_FOLDERS):
    root = Path(str(folder or ''))
    if not str(folder or '') or not root.is_dir():
        return ''
    relative, gog, steam, seen = [], False, False, 0
    for here, dirs, names in os.walk(root, followlinks=False):
        rel = os.path.relpath(here, root)
        depth = 0 if rel == '.' else rel.count(os.sep) + 1
        for name in names:
            low = name.casefold()
            relative.append(name if rel == '.' else f'{rel}/{name}')
            if depth <= 1 and low.startswith('goggame-') and low.endswith('.info'):
                gog = True
            if low in STEAM_OR_FIX:
                steam = True
        seen += 1
        if seen >= limit:
            break
    if marked(relative):
        return STORE
    return GOG if gog and not steam else ''


def stamp(game, folder, catalog=None):
    """The game row with ``delivered_edition`` set from its folder, or taken away when the folder no longer says one.
    And its store App ID from its catalogue entry when it has none, so that the end of the install can say what
    SplitDeck confirmed (Garry's Mod and Counter-Strike: Source ended on « Install complete », a console)."""
    try:
        delivered = edition(folder)
    except OSError:
        delivered = ''
    game = dict(game)
    if catalog is not None and game.get('catalog_id') and not game.get('store_appid'):
        from .library_store_appid import with_store_appid
        game = with_store_appid([game], catalog)[0]
    if delivered:
        game['delivered_edition'] = delivered
    else:
        game.pop('delivered_edition', None)
    return game


__all__ = ['GOG', 'STORE', 'edition', 'stamp']
