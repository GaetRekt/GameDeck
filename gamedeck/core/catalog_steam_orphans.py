"""Catalogue shortcuts whose game is gone from the catalogue.

« Alléger la bibliothèque Steam » starts from the catalogue: a shortcut the population created for a game that has
since left every source is never seen by it. Twelve of them stayed in the user's Steam library
after 13 505 placeholders were removed; their launcher was GameDeck's own (`catalog-<id>.sh`), their game nowhere.

The interface finds those launchers in Steam; this says which of their games are really gone: neither an entry of the
catalogue, nor the catalogue game of an installed one — the library keeps a game whose entry disappeared, and its
shortcut is how it is played.
"""
import re

MAX = 2000
_ID = re.compile(r'[A-Za-z0-9_.:-]{1,200}')
_LAUNCHER = re.compile(r'[A-Za-z0-9_.-]{1,240}\.sh')


def orphan_ids(app, catalog_ids):
    wanted = []
    for raw in catalog_ids if isinstance(catalog_ids, (list, tuple)) else []:
        if isinstance(raw, str) and _ID.fullmatch(raw) and raw not in wanted and len(wanted) < MAX:
            wanted.append(raw)
    if not wanted:
        return {'ok': True, 'ids': []}
    known = set(app.catalog.get_many(wanted))
    installed = {str(game.get('catalog_id') or '') for game in app.library.list() if isinstance(game, dict)}
    return {'ok': True, 'ids': [cid for cid in wanted if cid not in known and cid not in installed]}


def missing_launchers(app, names):
    """A shortcut whose GameDeck launcher file is gone launches nothing — a test
    shortcut once stood third on the console's home. Says which of these launcher files (names only,
    inside GameDeck's own folder) are gone; a game of the library keeps its shortcut, its launcher is written again."""
    folder = app.steam.launcher_dir
    if not folder.is_dir():
        return {'ok': True, 'names': []}   # the folder itself missing is no proof (storage not mounted)
    kept = {app.steam._name(game) + '.sh' for game in app.library.list() if isinstance(game, dict) and game.get('id')}
    out = []
    for raw in names if isinstance(names, (list, tuple)) else []:
        if len(out) < MAX and isinstance(raw, str) and _LAUNCHER.fullmatch(raw) and raw not in kept and raw not in out and not (folder / raw).exists():
            out.append(raw)
    return {'ok': True, 'names': out}
