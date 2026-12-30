"""The games SplitDeck's players confirmed they played two on one console.

SplitDeck writes ``~/.local/share/splitdeck/qualified.json``: ``{"version": 1, "games": [{"store_appid", "install_dir",
"handler", "source", "confirmed"}]}`` — a handler it ships (``splitdeck``), an automatic setting the players confirmed
(``auto``) or a personal one (``player``, not confirmed). The same game may appear more than once: one confirmed entry
is enough. GameDeck reads it, read only, 256 KiB at most, kept while the file does not change, and says « Peut se jouer à
deux avec SplitDeck » for an installed game found there by its store App ID or its install folder.
"""
import json
import os
from pathlib import Path

MAX_BYTES = 256 * 1024
MAX_GAMES = 5000
_cache = {'key': None, 'appids': frozenset(), 'dirs': frozenset()}


def index_path():
    from .splitdeck_photon import _home
    return _home() / '.local' / 'share' / 'splitdeck' / 'qualified.json'


def _dir(value):
    text = str(value or '').strip()
    return os.path.normpath(text).rstrip('/').casefold() if text.startswith('/') else ''


def _load(path):
    try:
        st = path.stat()
        key = (str(path), st.st_mtime_ns, st.st_size)
    except OSError:
        return frozenset(), frozenset()
    if _cache['key'] == key:
        return _cache['appids'], _cache['dirs']
    appids, dirs = set(), set()
    try:
        if not path.is_symlink() and st.st_size <= MAX_BYTES:
            doc = json.loads(path.read_text(encoding='utf-8', errors='replace'))
            games = doc.get('games') if isinstance(doc, dict) and doc.get('version') == 1 else []
            for row in (games if isinstance(games, list) else [])[:MAX_GAMES]:
                if not isinstance(row, dict) or row.get('confirmed') is not True:
                    continue
                try:
                    n = int(row.get('store_appid') or 0)
                except (TypeError, ValueError):
                    n = 0
                if 0 < n < 2 ** 31:
                    appids.add(n)
                if _dir(row.get('install_dir')):
                    dirs.add(_dir(row.get('install_dir')))
    except (OSError, ValueError):
        appids, dirs = set(), set()
    _cache.update(key=key, appids=frozenset(appids), dirs=frozenset(dirs))
    return _cache['appids'], _cache['dirs']


def confirmed(store_appid=0, install_dir='', path=None):
    """True when SplitDeck lists this game as confirmed for two on one console."""
    appids, dirs = _load(Path(path) if path else index_path())
    try:
        n = int(store_appid or 0)
    except (TypeError, ValueError):
        n = 0
    return bool((n and n in appids) or (_dir(install_dir) and _dir(install_dir) in dirs))


__all__ = ['confirmed', 'index_path']
