"""What `get_launch_status` says of a game started from its Steam shortcut.

Ravenswatch: started from its GameDeck shortcut, it was answered « never-launched » — the
status only knew the starts the backend made itself. A shortcut start leaves its own trace (the launcher script's
`launch-events.log` line at start, its `launch-<key>.last` at the end, `steam.launch_result`): the status now reads it
when the backend has none. Nothing is started, polled or written here.
"""
import time
from .i18n import tr

KEPT = 30 * 86400
TAIL = 64 * 1024


def _running_since(steam, game):
    """The start time of a shortcut start that has not ended yet, or 0."""
    from .user_io import safe_read_text
    key = steam._runtime_key(game)
    try:
        lines = safe_read_text(steam.home / 'Games/GameDeck/Runtime' / 'launch-events.log', max_bytes=512 * 1024).splitlines()[-400:]
    except Exception:
        return 0
    started = 0
    for line in lines:
        parts = line.split('\t')
        if len(parts) >= 3 and parts[2] == key and parts[0].isdigit():
            started = int(parts[0]) if parts[1] == 'start' else 0 if parts[1] == 'end' else started
    return started if started and time.time() - started < 7 * 86400 else 0


def shortcut_status(steam, game):
    """``{}`` when the shortcut left nothing, else a status in the shape of the backend's own."""
    if steam is None or not isinstance(game, dict) or not game.get('id'):
        return {}
    since = _running_since(steam, game)
    if since:
        return {'ok': True, 'state': 'running', 'via': 'steam-shortcut', 'started_at': since}
    last = steam.launch_result(game, KEPT) or {}
    if not last:
        return {}
    code = int(last.get('exit_code') or 0)
    return {'ok': code == 0, 'state': 'exited', 'via': 'steam-shortcut', **last,
            **({'error': tr(f'Lancement terminé avec le code {code} — voir son journal', f'Launch ended with code {code} — see its log')} if code else {})}


def launch_status(app, game_id):
    """The backend's own status, else the trace a start from the Steam shortcut left."""
    status = app.launcher.status(game_id)
    if status.get('state') == 'never-launched':
        status = shortcut_status(getattr(app, 'steam', None), app.library.get(game_id)) or status
    return status
