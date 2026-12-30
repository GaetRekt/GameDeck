"""« Nettoyage des restes » in Stockage: what uninstalled games and abandoned downloads left behind.

Listed, never removed by itself:

- ``staging``: download folders no transfer holds any more (core/staging_orphans);
- ``archive``: the archives and installers of games already installed, still in the staging folder (the same list,
  reason « installed »);
- ``prefix``: a Wine/Proton prefix below ``~/Games/GameDeck/Prefixes`` that belongs to no game of the library and to no
  transfer still under way, untouched for an hour (an install creates its prefix before its library row).

Each one is removed alone, on the player's word: listed again at that moment, removed only when it is still a leftover,
a real folder directly below GameDeck's own staging or prefix folder — nothing anywhere else. A prefix may hold the saves
of a game kept in its Windows profile (Documents, Saved Games, AppData): the list says how many such files it holds, and
the removal of a prefix that holds some is refused unless the request says it knows (``saves_ok``) — the confirmation
of the interface names them first.

Setting ``storage_leftovers`` (on by default), « Nettoyage des restes dans Stockage »: off, nothing is listed or removed.
"""
from __future__ import annotations

import os
import shutil
import time
from pathlib import Path

from .safety import safe_id

QUIET = 3600
MOST = 200
WALK = 200_000
SAVES_WALK = 20_000
DONE = {'installed', 'cancelled'}
# Folders of a Windows profile where games keep their saves, and what Wine/Proton put there themselves.
SAVE_PLACES = ('Documents', 'My Documents', 'Saved Games', 'AppData/Roaming', 'AppData/Local', 'AppData/LocalLow')
WINE_OWN = {'microsoft', 'temp', 'openal', 'wine_gecko', 'mono', 'cache', 'steam', 'd3dcache'}


def enabled(cfg) -> bool:
    return not (isinstance(cfg, dict) and cfg.get('storage_leftovers', True) is False)


def prefix_root(home) -> Path:
    return Path(home) / 'Games/GameDeck/Prefixes'


def _measure(path):
    """(bytes, most recent change) of a folder; links are not followed."""
    size, latest, seen = 0, os.lstat(path).st_mtime, 0
    for base, dirs, names in os.walk(path, followlinks=False):
        for name, is_file in [(d, False) for d in dirs] + [(n, True) for n in names]:
            try:
                info = os.lstat(os.path.join(base, name))
            except OSError:
                continue
            latest = max(latest, info.st_mtime)
            if is_file:
                size += info.st_size
            seen += 1
        if seen >= WALK:
            break
    return size, latest


def _drive_c(folder):
    """The ``drive_c`` folders of a prefix folder: ``<x>/drive_c``, ``<x>/<kind>/drive_c``, ``<x>/<kind>/pfx/drive_c``."""
    out = []
    for candidate in (folder / 'drive_c', *(child / 'drive_c' for child in _dirs(folder)), *(child / 'pfx/drive_c' for child in _dirs(folder))):
        if candidate.is_dir() and not candidate.is_symlink():
            out.append(candidate)
    return out


def _dirs(folder):
    try:
        return [Path(entry.path) for entry in os.scandir(folder) if entry.is_dir(follow_symlinks=False)][:16]
    except OSError:
        return []


def save_files(folder) -> int:
    """How many files a prefix holds where games keep their saves (Wine's and Proton's own files left out)."""
    count, seen = 0, 0
    for drive in _drive_c(folder):
        for user in _dirs(drive / 'users'):
            if user.name.casefold() == 'public':
                continue
            for place in SAVE_PLACES:
                top = user / place
                if not top.is_dir() or top.is_symlink():
                    continue
                for base, dirs, names in os.walk(top, followlinks=False):
                    if base == str(top):
                        dirs[:] = [d for d in dirs if d.casefold() not in WINE_OWN]
                    for name in names:
                        if not os.path.islink(os.path.join(base, name)) and name.casefold() not in {'desktop.ini', 'thumbs.db'}:
                            count += 1
                    seen += len(names) + len(dirs)
                    if seen >= SAVES_WALK:
                        return count
    return count


def _claimed_prefixes(app) -> set:
    """Names below Prefixes/ that a game of the library or a transfer still under way uses."""
    root, names = prefix_root(app.steam.home), set()

    def claim(raw):
        raw = str(raw or '').strip()
        if raw:
            names.update({raw, safe_id(raw)})

    def claim_path(raw):
        try:
            parts = Path(os.path.abspath(str(raw))).relative_to(os.path.abspath(root)).parts
        except (OSError, ValueError, TypeError):
            return
        if parts:
            names.add(parts[0])
    for game in app.library.list() or []:
        if isinstance(game, dict):
            claim(game.get('id'))
            if game.get('prefix'):
                claim_path(game.get('prefix'))
    pipe = getattr(app, 'torrent_pipeline', None)
    for job in (pipe.store.load() if pipe is not None else None) or []:
        if not isinstance(job, dict) or job.get('status') in DONE:
            continue
        for key in ('update_target_game_id', 'source_id', 'id', 'game_id'):
            claim(job.get(key))
        if job.get('prefix'):
            claim_path(job.get('prefix'))
    return names


def _prefixes(app, now, quiet):
    root = prefix_root(app.steam.home)
    try:
        entries = sorted(os.scandir(root), key=lambda entry: entry.name)
    except OSError:
        return []
    claimed, rows = _claimed_prefixes(app), []
    for entry in entries:
        if entry.name in claimed or entry.name.startswith('.') or entry.is_symlink() or not entry.is_dir(follow_symlinks=False):
            continue
        try:
            size, latest = _measure(entry.path)
        except OSError:
            continue
        if now - latest < quiet:
            continue
        rows.append({'id': 'prefix:' + entry.name, 'kind': 'prefix', 'name': entry.name, 'title': '', 'bytes': size,
                     'modified': int(latest), 'saves': save_files(Path(entry.path))})
        if len(rows) >= MOST:
            break
    return rows


def _staging(app, now, quiet):
    from .staging_orphans import list_orphans
    pipe = getattr(app, 'torrent_pipeline', None)
    if pipe is None:
        return []
    rows = []
    for row in list_orphans(pipe, now=now, quiet=quiet).get('items') or []:
        kind = 'archive' if row.get('reason') == 'installed' else 'staging'
        rows.append({'id': 'staging:' + row['name'], 'kind': kind, 'name': row['name'], 'title': row.get('title') or row.get('first') or '',
                     'bytes': int(row.get('bytes') or 0), 'modified': int(row.get('modified') or 0), 'saves': 0,
                     'reason': row.get('reason') or ''})
    return rows


def list_leftovers(app, now=None, quiet=QUIET) -> dict:
    if not enabled(app.settings.get()):
        return {'ok': False, 'off': True, 'items': [], 'bytes': 0}
    now = time.time() if now is None else now
    rows = _staging(app, now, quiet) + _prefixes(app, now, quiet)
    rows.sort(key=lambda row: -row['bytes'])
    return {'ok': True, 'items': rows, 'bytes': sum(row['bytes'] for row in rows)}


def remove_leftover(app, item_id, saves_ok=False, now=None, quiet=QUIET) -> dict:
    """Removes one leftover if it is still one now. ``saves_ok``: the player was told that this prefix holds saves."""
    if not enabled(app.settings.get()):
        return {'ok': False, 'off': True, 'error': 'off'}
    item_id = item_id if isinstance(item_id, str) else ''
    kind, _, name = item_id.partition(':')
    if kind not in {'staging', 'prefix'} or not name or name in {'.', '..'} or '/' in name or '\0' in name:
        return {'ok': False, 'error': 'unknown'}
    now = time.time() if now is None else now
    if kind == 'staging':
        from .staging_orphans import remove_orphans
        pipe = getattr(app, 'torrent_pipeline', None)
        if pipe is None:
            return {'ok': False, 'error': 'unknown'}
        out = remove_orphans(pipe, [name], now=now, quiet=quiet)
        return {'ok': bool(out.get('removed')), 'bytes': int(out.get('bytes') or 0), **({} if out.get('removed') else {'error': 'kept'})}
    row = next((r for r in _prefixes(app, now, quiet) if r['name'] == name), None)
    root = prefix_root(app.steam.home)
    path = root / name
    if row is None or path.parent != root or path.is_symlink() or not path.is_dir():
        return {'ok': False, 'error': 'kept'}
    if row['saves'] and saves_ok is not True:
        return {'ok': False, 'error': 'saves', 'saves': row['saves']}
    try:
        shutil.rmtree(path)
    except OSError:
        return {'ok': False, 'error': 'kept'}
    try:
        app.logs.add('info', f"restes : préfixe sans jeu supprimé · {name[:80]} · {row['bytes']} octets" + (f" · {row['saves']} fichiers de sauvegarde" if row['saves'] else ''))
    except Exception:
        pass
    return {'ok': True, 'bytes': row['bytes']}


__all__ = ['QUIET', 'enabled', 'list_leftovers', 'prefix_root', 'remove_leftover', 'save_files']
