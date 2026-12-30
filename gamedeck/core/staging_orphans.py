"""Download folders that no transfer holds any more.

A 32.5 GB partial archive sat in the staging folder with no transfer left to show it; the
machine went from 14 to 44 GB free once it was removed by hand. The installers of three games
stayed there, 8.9 GB, beside transfers marked « installé ».

GameDeck lists such folders and removes them only when asked, never by itself. A folder is left alone:

- while a transfer can still act on it — every transfer but one that is installed or cancelled (cancelled torrents
  kept 8 GB and more there; a complete one can still be taken again by GameDeck, so it is listed, never removed by
  itself — a cancel that asked for its files gives them back alone, core/staging_release);
- when it belongs to a torrent kept to seed, or to any torrent qBittorrent still knows;
- when it was touched during the last hour: a transfer creates its folder before its row.

A folder is checked again at the moment it is removed, and only a real folder directly below the staging folder is
ever removed.
"""
from __future__ import annotations

import os
import shutil
import time
from pathlib import Path

QUIET = 3600
MOST = 200
WALK = 200_000
PATHS = ('save_path', 'content_path', 'extracted_root', 'install_work_root')
HELD = object()


def _folder(root, raw):
    """The folder directly below the staging root a recorded path lies in, or ''."""
    raw = str(raw or '').strip()
    if not raw:
        return ''
    try:
        parts = Path(os.path.abspath(raw)).relative_to(os.path.abspath(root)).parts
    except (OSError, ValueError):
        return ''
    return parts[0] if parts and parts[0] not in {'.', '..'} else ''


def _over(job, seeding):
    """Why this transfer no longer needs its folder, or '' while it can still act on it."""
    status, kind = job.get('status'), job.get('type')
    if status == 'installed':
        return '' if kind == 'torrent' and seeding else 'installed'
    return 'cancelled' if status == 'cancelled' else ''


def _claims(pipe):
    """({folder: HELD or (reason, title of its transfer)}, whether qBittorrent could be asked)."""
    root, claims = pipe.root, {}
    try:
        seeding = bool(pipe._keep_seeding())
    except Exception:
        seeding = True
    for job in pipe.store.load() or []:
        if not isinstance(job, dict):
            continue
        reason = _over(job, seeding)
        claim = (reason, str(job.get('display_title') or job.get('title') or '')[:160]) if reason else HELD
        for name in {str(job.get('id') or ''), *(_folder(root, job.get(key)) for key in PATHS)} - {''}:
            if claim is HELD or name not in claims:   # A transfer that still acts on a folder holds it against all others.
                claims[name] = claim
    library = getattr(pipe, 'library', None)
    for game in library.list() if hasattr(library, 'list') else []:
        for name in {_folder(root, game.get(key)) for key in ('install_dir', 'executable')} - {''}:
            claims[name] = HELD   # A game of the library started from its download
    asked = True
    try:
        rows = pipe.qbit.client().info()
        for row in rows if isinstance(rows, list) else []:
            if isinstance(row, dict):
                for name in {_folder(root, row.get(key)) for key in ('save_path', 'content_path')} - {''}:
                    claims[name] = HELD
    except Exception:
        asked = False  # Not running, not configured: the transfers above are all that can hold a folder.
    return claims, asked


def _measure(path):
    """(bytes, files, most recent change) of a folder; symbolic links are not followed."""
    size = files = 0
    latest = os.lstat(path).st_mtime
    for base, dirs, names in os.walk(path, followlinks=False):
        for name in dirs:
            try:
                latest = max(latest, os.lstat(os.path.join(base, name)).st_mtime)
            except OSError:
                pass
        for name in names:
            try:
                info = os.lstat(os.path.join(base, name))
            except OSError:
                continue
            latest = max(latest, info.st_mtime)
            size += info.st_size
            files += 1
        if files >= WALK:
            break
    return size, files, latest


def _candidates(pipe, now, quiet):
    claims, asked = _claims(pipe)
    rows = []
    try:
        entries = sorted(os.scandir(pipe.root), key=lambda entry: entry.name)
    except OSError:
        return [], asked
    for entry in entries:
        claim = claims.get(entry.name, ('unknown', ''))
        if claim is HELD or entry.name.startswith('.') or entry.is_symlink() or not entry.is_dir(follow_symlinks=False):
            continue
        try:
            size, files, latest = _measure(entry.path)
            first = next((name for name in sorted(os.listdir(entry.path)) if not name.startswith('.')), '')
        except OSError:
            continue
        if now - latest < quiet:
            continue
        rows.append({'name': entry.name, 'reason': claim[0], 'title': claim[1], 'bytes': size, 'files': files,
                     'modified': int(latest), 'first': first[:120]})
        if len(rows) >= MOST:
            break
    return rows, asked


def list_orphans(pipe, now=None, quiet=QUIET):
    rows, asked = _candidates(pipe, time.time() if now is None else now, quiet)
    return {'ok': True, 'items': rows, 'bytes': sum(row['bytes'] for row in rows), 'qbittorrent_asked': asked}


def remove_orphans(pipe, names, now=None, quiet=QUIET):
    """Remove the named folders that are still orphans now. Returns what was removed and what was refused."""
    wanted = {name for name in names if isinstance(name, str)} if isinstance(names, list) else set()
    rows, _ = _candidates(pipe, time.time() if now is None else now, quiet)
    current = {row['name']: row for row in rows}
    removed, refused, freed = [], [], 0
    for name in sorted(wanted):
        row, path = current.get(name), Path(pipe.root) / name
        if row is None or path.parent != Path(pipe.root) or path.is_symlink() or not path.is_dir():
            refused.append(name)
            continue
        try:
            shutil.rmtree(path)
        except OSError:
            refused.append(name)
            continue
        removed.append(name)
        freed += row['bytes']
    return {'ok': not refused, 'removed': removed, 'refused': refused, 'bytes': freed}
