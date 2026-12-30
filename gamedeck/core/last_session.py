"""The last time a game was played: how long, when it ended and how many achievements it unlocked — for its page.

The catalogue keeps a game's total time and the date of its last session, not that session's length. It is written once,
when the game ends, in a small file of its own. A session under a minute (a launcher that closed, a start that failed)
does not take the place of the last real one.
"""
import json
import threading

from .atomic_io import atomic_read_text, atomic_write_text

SCHEMA = 1
SHORTEST = 60     # seconds
MOST = 400        # games kept, the most recently played
MAX_BYTES = 1024 * 1024
_lock = threading.Lock()


def _path(app):
    return app.settings_dir / 'last-sessions.json'


def _number(value):
    try:return max(0, int(value or 0))
    except (TypeError, ValueError, OverflowError):return 0


def _load(app):
    try:document = json.loads(atomic_read_text(_path(app), max_bytes=MAX_BYTES))
    except (OSError, ValueError):return {}
    rows = document.get('games') if isinstance(document, dict) and document.get('schema') == SCHEMA else None
    return {str(k): v for k, v in rows.items() if isinstance(v, dict)} if isinstance(rows, dict) else {}


def note(app, app_id, running, result):
    """Called with the answer to a game's end. Never an error for whoever ends the session."""
    try:
        seconds = _number(result.get('seconds')) if isinstance(result, dict) and not running and result.get('state') == 'stopped' else 0
        if seconds < SHORTEST:return
        entry = app.catalog.by_appid(app_id)
        if not entry or not entry.get('last_played'):return
        achievements = result.get('achievements') if isinstance(result.get('achievements'), dict) else {}
        with _lock:
            rows = _load(app)
            rows[str(entry['id'])] = {'ended': _number(entry['last_played']), 'seconds': seconds, 'new': _number(achievements.get('new_count'))}
            if len(rows) > MOST:rows = dict(sorted(rows.items(), key=lambda row: -_number(row[1].get('ended')))[:MOST])
            atomic_write_text(_path(app), json.dumps({'schema': SCHEMA, 'games': rows}, separators=(',', ':')))
    except Exception as exc:  # noqa: BLE001
        from .redaction import redact_text
        app.logs.add('warning', f'dernière partie non enregistrée : {redact_text(exc)}')


def last_session(app, catalog_id):
    """``{'ended', 'seconds', 'new'}`` of the game's last session, or None."""
    entry = app.catalog.get(catalog_id) or {}
    with _lock:rows = _load(app)
    known = [rows[key] for key in [str(catalog_id), *map(str, entry.get('retired_catalog_ids') or [])] if key in rows]   # an entry joined with this one keeps its last session
    if not known:return None
    last = max(known, key=lambda row: _number(row.get('ended')))
    return {name: _number(last.get(name)) for name in ('ended', 'seconds', 'new')}
