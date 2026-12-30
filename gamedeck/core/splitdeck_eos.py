"""The games SplitDeck plays two on one console through EOS Reimagined.

An Online-Fix edition whose multiplayer signs in to Epic (``[EOSAuthWrapper]``) is not lost for two players on
the same console when SplitDeck has a handler that swaps its Epic library for EOS Reimagined (free, GPL-3.0). SplitDeck
0.3.187 writes the list of those handlers to ``~/.local/share/splitdeck/eos-games.json`` (version 1: ``games`` with
``steam_appid`` and ``exec``, the file name of the game's program). GameDeck only reads it, bounded, and says so for
those games only; an absent file, another version or anything unreadable leaves the Epic message as it was.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

FILE = Path('.local/share/splitdeck/eos-games.json')
MAX_BYTES = 256 * 1024
_cache: dict = {'key': None, 'appids': frozenset(), 'execs': frozenset()}


def _home() -> Path:
    try:
        from .user_context import active
        ctx = active()
        home = getattr(ctx, 'home', None) if ctx is not None else None
        if home:
            return Path(str(home))
    except Exception:
        pass
    return Path(os.environ.get('DECKY_USER_HOME') or Path.home())


def _load(path: Path):
    try:
        st = path.stat()
    except OSError:
        return frozenset(), frozenset()
    key = (str(path), st.st_mtime_ns, st.st_size)
    if _cache['key'] == key:
        return _cache['appids'], _cache['execs']
    appids, execs = set(), set()
    try:
        if st.st_size <= MAX_BYTES and not path.is_symlink():
            doc = json.loads(path.read_bytes()[:MAX_BYTES])
            if isinstance(doc, dict) and doc.get('version') == 1 and isinstance(doc.get('games'), list):
                for row in doc['games'][:500]:
                    if not isinstance(row, dict):
                        continue
                    try:
                        aid = int(row.get('steam_appid') or 0)
                    except (TypeError, ValueError):
                        aid = 0
                    if aid > 0:
                        appids.add(aid)
                    name = str(row.get('exec') or '').replace('\\', '/').rsplit('/', 1)[-1].strip().casefold()
                    if name:
                        execs.add(name)
    except (OSError, ValueError, TypeError):
        appids, execs = set(), set()
    _cache.update(key=key, appids=frozenset(appids), execs=frozenset(execs))
    return _cache['appids'], _cache['execs']


def qualified(game, home: Path | None = None) -> bool:
    """True when SplitDeck lists this game (by its Steam AppID, else its program's file name) as playable two on one
    console with EOS Reimagined."""
    if not isinstance(game, dict):
        return False
    appids, execs = _load((home or _home()) / FILE)
    if not appids and not execs:
        return False
    profile = game.get('onlinefix_profile') if isinstance(game.get('onlinefix_profile'), dict) else {}
    for value in (game.get('steam_appid'), game.get('store_appid'), profile.get('steam_appid')):
        try:
            if int(value or 0) in appids:
                return True
        except (TypeError, ValueError):
            pass
    exe = str(game.get('executable') or '').replace('\\', '/').rsplit('/', 1)[-1].strip().casefold()
    return bool(exe and exe in execs)


__all__ = ['FILE', 'qualified']
