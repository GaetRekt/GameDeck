"""What an earlier version wrote in CB Launcher's « Launch Options » is taken back.

Those two versions wrote `+set gamedeck_window <time> +set r_fullscreen 0` in that setting when a Call of Duty 2 or
Call of Duty 4 was about to start on an NVIDIA card under gamescope, and removed it a minute later. Tried on the second
console, the window changed nothing to the stop it was written for (the cause was that machine's
NVIDIA driver, which could not allocate memory). Nothing writes it any more; a console where the plugin was reloaded during that minute may still hold it,
so it is removed when a game of the launcher is about to start. What someone typed in the setting stays.
"""
import json
import re

KEYS = ('cod4x', 'cod2x')
MARK = re.compile(r'(?:^| )\+set gamedeck_window (\d{1,12}) \+set r_fullscreen 0(?= |$)')
MAX_PROPERTIES = 128 * 1024


def without(value):
    """The setting without GameDeck's window option, wherever it stands in it."""
    return ' '.join(MARK.sub(' ', value).split()) if isinstance(value, str) else ''


def forget(service, pid):
    """Removes the option from this association's settings. Returns True when the file changed."""
    from . import community_join_cb as cb
    from .user_io import safe_atomic_write, safe_read_bytes
    if not cb.owns(service, pid):
        return False
    with service.lock:
        path = cb._properties(service, pid)
        if path.is_symlink() or not path.is_file():
            return False
        try:
            data = json.loads(safe_read_bytes(path, ctx=service.app.user, max_bytes=MAX_PROPERTIES))
        except (OSError, ValueError, RecursionError):
            return False
        if not isinstance(data, dict):
            return False
        changed = False
        for name in (key + '-launch-options' for key in KEYS):
            value = data.get(name)
            if not isinstance(value, str) or not MARK.search(value):
                continue
            rest = without(value)
            if rest:
                data[name] = rest
            else:
                data.pop(name)
            changed = True
        if changed:
            safe_atomic_write(path, json.dumps(data, indent=4).encode('utf-8'), path.stat().st_mode & 0o777, ctx=service.app.user)
        return changed


def before_launch(app, game_id):
    """Called when a way to play has just been chosen for a game, and before a server is joined: never raises."""
    try:
        from .community_access import service_for
        return forget(service_for(app), game_id)
    except Exception:
        return False
