"""Waiting launchers nobody points to any more.

A catalogue game shown in Steam before it is installed gets a small launcher that only says « pas installé »
(`steam.catalog_stage`). « Alléger la bibliothèque Steam » removes the shortcut and the AppID the catalogue kept
for it, not that file: 13 968 of them were found in the launcher
folder of one console, and Steam named none.

A file goes only when everything says it is GameDeck's and unused: its name is a catalogue identifier, its bytes are
exactly what GameDeck writes for a game that is not installed, it is more than a day old, Steam's shortcut files do
not name it, and neither the catalogue nor the library holds a shortcut or an installation for that game. When
Steam's files cannot be read, nothing is removed.
"""
import os
import re
import stat
import time
from pathlib import Path

NAME = re.compile(r'catalog-(gd-[0-9a-f]{16})\.sh')
AGE = 86400
CHUNK = 400
HELD = ('steam_appid', 'installed', 'installed_game_id', 'install_present', 'adopted_shortcut')
STEAM = ('.local/share/Steam', '.steam/steam', '.var/app/com.valvesoftware.Steam/.local/share/Steam')
_NAMED = re.compile(rb'/launchers/([A-Za-z0-9_.-]{1,80})\.sh')


def waiting_text(safe):
    """The whole launcher of a catalogue game that is not installed. It opens nothing: a second window would take
    the focus in game mode. It notes the press and ends well."""
    return ('#!/usr/bin/env bash\nset -e\n'
            'mkdir -p "$HOME/Games/GameDeck/Runtime"\n'
            f'date -Is > "$HOME/Games/GameDeck/Runtime/{safe}-install-required.txt"\n'
            "printf '%s\n' 'GameDeck: ce jeu n’est pas installé; ouvre la fiche et sélectionne Installer.' >&2\n"
            'exit 0\n')


def named_by_steam(home):
    """The launchers Steam's shortcut files name; None when that cannot be told."""
    names, seen, read = set(), set(), False
    for rel in STEAM:
        root = Path(home) / rel / 'userdata'
        try:
            real = root.resolve()
            if real in seen or not root.is_dir():
                continue
            seen.add(real)
            for path in sorted(root.glob('*/config/shortcuts.vdf')):
                names.update(found.decode('ascii') for found in _NAMED.findall(path.read_bytes()))
                read = True
        except OSError:
            return None
    return names if read else None


def _ours(path, stem):
    want = waiting_text(stem).encode('utf-8')
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    except OSError:
        return False
    try:
        return os.read(fd, len(want) + 1) == want
    except OSError:
        return False
    finally:
        os.close(fd)


def sweep(app, now=None, limit=50000):
    out = {'ok': True, 'removed': 0, 'kept': 0}
    folder = Path(app.steam.launcher_dir)
    named = named_by_steam(app.steam.home)
    if named is None:
        return {**out, 'skipped': 'steam'}
    now = time.time() if now is None else now
    found = []
    try:
        with os.scandir(folder) as rows:
            for row in rows:
                match = NAME.fullmatch(row.name)
                if not match:
                    continue
                state = row.stat(follow_symlinks=False)
                if not stat.S_ISREG(state.st_mode) or now - state.st_mtime < AGE or row.name[:-3] in named or len(found) >= limit:
                    out['kept'] += 1
                    continue
                found.append((row.name[:-3], match.group(1)))
    except OSError:
        return {**out, 'ok': False}
    installed = {str(game.get('catalog_id') or '') for game in app.library.list() if isinstance(game, dict)}
    runtime = Path(app.steam.home) / 'Games/GameDeck/Runtime'
    for start in range(0, len(found), CHUNK):
        part = found[start:start + CHUNK]
        known = app.catalog.get_many([cid for _stem, cid in part])
        for stem, cid in part:
            row = known.get(cid) or {}
            path = folder / f'{stem}.sh'
            if cid in installed or any(row.get(key) for key in HELD) or not _ours(path, stem):
                out['kept'] += 1
                continue
            try:
                path.unlink()
            except OSError:
                out['kept'] += 1
                continue
            out['removed'] += 1
            try:
                (runtime / f'{stem}-install-required.txt').unlink()
            except OSError:
                pass
    return out
