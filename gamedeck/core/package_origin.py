"""The edition a package really is, by its files, not by the label of the source it came from.

Empyrion: Galactic Survival came from a source the catalogue
labels « Online-Fix », and the installed package is CODEX's edition (version 1.5.3, 2019): CODEX's Steam emulator
(``steamclient64.dll`` and ``steam_appid.txt`` in ``Client/``), the name « CODEX » in the game, a ``Steam/CODEX`` folder
in the prefix. ``OnlineFix64.dll`` is only in ``DedicatedServer/``. Such an edition plays alone (or on the local network
when the game allows it): it does not join players over the Internet, and it opens no Steam lobby for a friend.

The analysis says it (``package_origin: 'codex'``), the installed game keeps it, and what is said of playing online —
the launch descriptor SplitDeck reads, a lobby offered to a friend, a missing Steam identity — no longer leans on the
Online-Fix profile that the server's library made. The launch itself is left as it is: the game reaches its menu.

A CODEX edition, outside a dedicated server's folder: ``codex.ini``, a ``steam_emu.ini`` that names CODEX, a folder named
``CODEX``, or ``steamclient(64).dll`` beside ``steam_appid.txt`` without Goldberg's own files (``steam_settings``,
``ColdClientLoader.ini``) in that folder — and no Online-Fix file anywhere outside a server's folder.
"""
import os
from pathlib import Path
from .i18n import tr

CODEX = 'codex'
HINT = ("Édition CODEX : le paquet installé contient l'émulateur Steam de CODEX, pas le correctif Online-Fix annoncé par "
        "la source. Pas de jeu en ligne par Internet ni de salon Steam entre amis avec cette édition.")
HINT_EN = ("CODEX edition: the installed package holds CODEX's Steam emulator, not the Online-Fix the source announced. "
           "No online play over the Internet nor Steam lobby between friends with this edition.")
FIX = frozenset(('onlinefix.ini', 'onlinefix.dll', 'onlinefix64.dll', 'onlinefix32.dll'))
CLIENTS = frozenset(('steamclient.dll', 'steamclient64.dll'))
GOLDBERG = frozenset(('coldclientloader.ini', 'steam_interfaces.txt'))
NAMES = FIX | CLIENTS | GOLDBERG | {'steam_appid.txt', 'codex.ini', 'steam_emu.ini'}
FOLDERS = frozenset(('codex', 'steam_settings'))
MAX_FILES = 12000      # the same bound as the Online-Fix scan of an installed game
MAX_INI = 256 * 1024
WINDOWS = ('wine', 'proton', 'umu')


def _parts(rel):
    return [x.casefold() for x in str(rel).replace('\\', '/').split('/') if x]


def _server(folders):
    from .server_package import _FOLDER
    return any(_FOLDER.search(part) for part in folders)


def _names_codex(path):
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_INI:
            return False
        return b'CODEX' in path.read_bytes().upper()
    except OSError:
        return False


def origin(relative_paths, base=None):
    """``'codex'`` for the relative paths of a package (any separator) that make a CODEX edition, ``''`` otherwise.
    ``base`` is where they are, to read a ``steam_emu.ini``; without it that file says nothing."""
    beside, goldberg, codex = {}, set(), False
    for rel in relative_paths:
        parts = _parts(rel)
        if not parts or _server(parts[:-1]):
            continue
        name, folder = parts[-1], '/'.join(parts[:-1])
        if name in FIX:
            return ''
        if 'steam_settings' in parts[:-1]:
            goldberg.add('/'.join(parts[:parts.index('steam_settings')]))
        if name in GOLDBERG:
            goldberg.add(folder)
        codex = codex or name == 'codex.ini' or CODEX in parts[:-1] or (
            name == 'steam_emu.ini' and base is not None and _names_codex(Path(base) / str(rel).replace('\\', '/')))
        if name in CLIENTS or name == 'steam_appid.txt':
            beside.setdefault(folder, set()).add('client' if name in CLIENTS else 'appid')
    pair = any(found == {'client', 'appid'} and folder not in goldberg for folder, found in beside.items())
    return CODEX if codex or pair else ''


def mark(out, files, base):
    """Adds ``package_origin`` to an analysis whose ``files`` (under ``base``) make a CODEX edition."""
    rels = []
    for p in files:
        try:
            rels.append(str(Path(p).relative_to(base)))
        except ValueError:
            continue
    found = origin(rels, base)
    if found:
        out['package_origin'] = found
    return out


def of_folder(root, limit=MAX_FILES):
    """The origin of an installed folder (bounded walk, links not followed; ``''`` when the walk is cut short)."""
    root, seen, rels = Path(str(root)), 0, []
    for here, dirs, names in os.walk(root, followlinks=False):
        dirs[:] = [d for d in dirs if not os.path.islink(os.path.join(here, d))]
        inside = Path(here).relative_to(root)
        under = any(part.casefold() in FOLDERS for part in inside.parts)
        for name in names:
            seen += 1
            if seen > limit:
                return ''
            if under or name.casefold() in NAMES:
                rels.append(str(inside / name))
    return origin(rels, root)


def of_game(game):
    """The origin of an installed Windows game: its saved one, else read from its folder."""
    game = game if isinstance(game, dict) else {}
    if 'package_origin' in game:
        return str(game.get('package_origin') or '')
    if str(game.get('runner') or '') not in WINDOWS:
        return ''
    from .onlinefix_compat import _root
    root = _root(game)
    return of_folder(root) if root is not None else ''


def stamp(game, logs=None):
    """The game with its origin read from its files (at each installation or update), said in the log when CODEX."""
    try:
        found = of_game({k: v for k, v in game.items() if k != 'package_origin'})
    except Exception:
        return game
    if found and logs:
        try:
            logs.add('info', f"{game.get('title')}: {HINT}")
        except Exception:
            pass
    return {**game, 'package_origin': found}


def codex(game):
    """True for an installed game saved as a CODEX edition (no folder is read)."""
    return isinstance(game, dict) and game.get('package_origin') == CODEX


def descriptor(game):
    """What the launch descriptor says of the package's edition."""
    found = of_game(game)
    return {'package_origin': found, 'internet_play': False if found == CODEX else None,
            'package_origin_note': tr(HINT, HINT_EN) if found == CODEX else ''}


__all__ = ['CODEX', 'HINT', 'codex', 'descriptor', 'mark', 'of_folder', 'of_game', 'origin', 'stamp']
