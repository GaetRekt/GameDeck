"""While a game's bundled Windows components are being installed, the screen is black: it is said.

Seen on a console: the first launch of a game ran DirectX's setup and the redistributables
found in the game's folder before the game itself, and for a minute the screen showed nothing — the player could not
tell a preparation from a launch that had failed. The helper that runs them from the Steam shortcut leaves a small file
while it works and removes it when it has finished; the backend reads it for the interface, which says it once.

The file holds the game's identifier, a title when the helper has it, a count and a time: no path, nothing of the
game's files. A file older than a quarter of an
hour is a helper that was killed: it is not said, and the next reading removes nothing — the next launch replaces it.
"""
import json
import os
import time

from .windows_deps import marker_path

FRESH = 15 * 60
MAX_BYTES, MAX_SEEN = 4096, 64
SUFFIX = '.working.json'


def working_path(home, game_id):
    path = marker_path(home, game_id)
    return path.with_name(path.stem + SUFFIX)


def begin(home, game, items, now=time.time):
    """Called by the helper before the first component runs."""
    from .user_context import active
    from .user_io import safe_atomic_write
    path, ctx = working_path(home, game['id']), active()
    if ctx:
        ctx.ensure_dir(path.parent, 0o700)
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
    payload = {'id': str(game['id'])[:300], 'title': str(game.get('title') or '')[:120], 'count': len(items), 'at': int(now())}
    if any(isinstance(it, dict) and it.get('verb') for it in items):
        payload['framework'] = True                       # .NET Framework 4.8 by winetricks, about ten minutes
    safe_atomic_write(path, json.dumps(payload).encode('utf-8'), 0o600, ctx=ctx)


def end(home, game_id):
    """Called by the helper when it has finished, whatever happened."""
    try:
        path = working_path(home, game_id)
        if not path.is_symlink():
            path.unlink()
    except OSError:
        pass


def current(home, now=time.time):
    """``{'working': True, 'title': …, 'count': …, 'since': …, 'id': …}`` for the most recent preparation still under way."""
    from .user_context import active
    from .user_io import safe_read_text
    folder, found = working_path(home, 'x').parent, None
    try:
        with os.scandir(folder) as entries:
            names = [entry.name for index, entry in enumerate(entries) if index < MAX_SEEN and entry.name.endswith(SUFFIX) and not entry.is_symlink()]
    except OSError:
        return {'working': False}
    for name in names:
        try:
            data = json.loads(safe_read_text(folder / name, ctx=active(), max_bytes=MAX_BYTES, encoding='utf-8'))
            started, count = data.get('at'), data.get('count')
        except (OSError, ValueError, PermissionError, AttributeError):
            continue
        framework = data.get('framework') is True
        if type(started) is not int or type(count) is not int or not 0 < count <= 64 or not 0 <= now() - started < FRESH * (4 if framework else 1):
            continue
        if found is None or started > found['since']:
            text = lambda key, most: data[key][:most] if isinstance(data.get(key), str) else ''
            found = {'working': True, 'title': text('title', 120), 'count': count, 'since': started, 'id': text('id', 300), **({'framework': True} if framework else {})}
    return found or {'working': False}


def said(app):
    """What the interface is told: the same, with the game's title read in the library when the helper did not have it
    (the plan a shortcut carries holds no title), and without the game's identifier."""
    found = current(app.home)
    if not found.get('working'):
        return {'working': False}
    game_id = found.pop('id', '')
    if not found['title'] and game_id:
        game = app.library.get(game_id)
        found['title'] = str(game.get('title') or '')[:120] if isinstance(game, dict) else ''
    return found
