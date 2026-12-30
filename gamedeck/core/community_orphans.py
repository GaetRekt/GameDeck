"""Associations left behind by a game GameDeck itself removed.

An association is tied to one library game. When that game is uninstalled or detached, its
wrapper can no longer start anything. The record is only *marked* here, at the moment GameDeck
removes the game: an unreadable or empty library is never taken as proof that a game is gone.
The frontend then retires each marked association through the ordinary removal path, which
also removes the Steam shortcut when Steam still reports this exact wrapper.
"""
import re
from pathlib import Path

from .store import JsonStore

PAIR = re.compile(r'community-[0-9a-f]{24}')


def _store(app):
    service = getattr(app, 'community_launchers', None)
    return service.store if service is not None else JsonStore(Path(app.settings_dir) / 'community-launchers.json', {})


def mark_game_removed(app, game_id):
    """Mark every association of this game. Returns how many were newly marked; never raises."""
    if not isinstance(game_id, str) or not game_id:
        return 0
    try:
        store = _store(app)
        with store.lock:
            state = store.load()
            rows = [row for row in state.values() if isinstance(row, dict) and row.get('game_id') == game_id and row.get('orphaned') is not True] if isinstance(state, dict) else []
            for row in rows:
                row['orphaned'] = True
            if rows:
                store.save(state)
        return len(rows)
    except Exception:
        return 0


def pending(service):
    """Marked associations whose game is still absent. A game that is back keeps its association."""
    state = service.store.load()
    pairs = []
    for pid, row in (state.items() if isinstance(state, dict) else ()):
        if not isinstance(pid, str) or not PAIR.fullmatch(pid) or not isinstance(row, dict) or row.get('orphaned') is not True:
            continue
        if service.app.library.get(row.get('game_id')) is None:
            pairs.append(pid)
    return {'ok': True, 'pairs': pairs[:64]}
