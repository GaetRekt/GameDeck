"""The games SplitDeck's players confirmed they played two on one console.

SplitDeck writes ``~/.local/share/splitdeck/qualified.json``: ``{"version": 1, "games": [{"store_appid", "install_dir",
"handler", "source", "confirmed"}]}`` — a handler it ships (``splitdeck``), an automatic setting the players confirmed
(``auto``) or a personal one (``player``, not confirmed). The same game may appear more than once: one confirmed entry
is enough. GameDeck reads it, read only, 256 KiB at most, kept while the file does not change, and says « Peut se jouer à
deux avec SplitDeck » for an installed game found there by its store App ID or its install folder — « à plusieurs » when the
handler SplitDeck ships for it takes more than two players (its ``max_players``, 2 for most of them).
"""
import json
import os
import re
from pathlib import Path

MAX_BYTES = 256 * 1024
MAX_GAMES = 5000
_cache = {'key': None, 'appids': {}, 'dirs': {}}   # each with its handlers
_HANDLER = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,120}')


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
        return {}, {}
    if _cache['key'] == key:
        return _cache['appids'], _cache['dirs']
    appids, dirs = {}, {}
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
                    appids.setdefault(n, []).append(str(row.get('handler') or ''))
                if _dir(row.get('install_dir')):
                    dirs.setdefault(_dir(row.get('install_dir')), []).append(str(row.get('handler') or ''))
    except (OSError, ValueError):
        appids, dirs = {}, {}
    _cache.update(key=key, appids=appids, dirs=dirs)
    return _cache['appids'], _cache['dirs']


def _handlers(store_appid, install_dir, path):
    """The handlers under which SplitDeck lists this game, None when it does not."""
    appids, dirs = _load(Path(path) if path else index_path())
    try:
        n = int(store_appid or 0)
    except (TypeError, ValueError):
        n = 0
    if n and n in appids:
        return appids[n]
    return dirs.get(_dir(install_dir)) if _dir(install_dir) else None


def confirmed(store_appid=0, install_dir='', path=None):
    """True when SplitDeck lists this game as confirmed for two on one console."""
    return _handlers(store_appid, install_dir, path) is not None


def _max_players(handler):
    """How many players a handler of the installed SplitDeck takes; 2 when it does not say."""
    from .splitdeck_photon import _json, plugins_dir
    if not _HANDLER.fullmatch(handler):
        return 2
    found = _json(plugins_dir() / 'SplitDeck' / 'py_modules' / 'splitdeck' / 'handlers' / handler / 'handler.json').get('max_players')
    return found if isinstance(found, int) and not isinstance(found, bool) else 2


def more_than_two(store_appid=0, install_dir='', path=None):
    """True when a confirmed game is played by three or four too: « à plusieurs », never said of a game confirmed for two."""
    return any(_max_players(handler) > 2 for handler in _handlers(store_appid, install_dir, path) or ())


__all__ = ['confirmed', 'index_path', 'more_than_two']
