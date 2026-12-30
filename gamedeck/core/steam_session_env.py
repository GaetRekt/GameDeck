"""The graphical session a game or an installer started by GameDeck itself belongs to.

Steam's Game mode ran inside a desktop session. `launch_game` took
the display of the first process of the user whose name or command line mentions Steam — there, a process of the
desktop (``DISPLAY=:0``) — and the window of the game opened where Game mode (``DISPLAY=:1``) does not show it.

The session is the Steam client's own. Among the user's processes that carry a display, the client (``steam``) that
also carries gamescope's socket comes first, then the client, then Steam's helpers, and only then a process whose
command line merely mentions Steam, as before. Nothing but the session keys is kept from what is read.
"""
from pathlib import Path

GAME_MODE = 'GAMESCOPE_WAYLAND_DISPLAY'
BEST = 3


def score(comm, env):
    """How surely this process is the Steam client of the session the player looks at."""
    if comm == 'steam':
        return BEST if env.get(GAME_MODE) else 2
    return 1 if 'steam' in comm else 0


def _environment(proc):
    rows = {}
    for row in (proc / 'environ').read_bytes().split(b'\0'):
        if b'=' in row:
            key, value = row.split(b'=', 1)
            rows[key.decode(errors='ignore')] = value.decode(errors='ignore')
    return rows


def session_keys(uid, keys, root='/proc'):
    """The session keys of the best Steam process of ``uid``, or {} when none carries a display."""
    try:
        entries = sorted((p for p in Path(root).iterdir() if p.name.isdigit()), key=lambda p: int(p.name))
    except OSError:
        return {}
    best, kept = -1, {}
    for proc in entries:
        try:
            if proc.stat().st_uid != uid:
                continue
            comm = (proc / 'comm').read_text(errors='ignore').strip().lower()
            if 'steam' not in comm and 'steam' not in (proc / 'cmdline').read_bytes().replace(b'\0', b' ').decode(errors='ignore').lower():
                continue
            env = _environment(proc)
        except OSError:
            continue
        if not (env.get('DISPLAY') or env.get('WAYLAND_DISPLAY')):
            continue
        rank = score(comm, env)
        if rank > best:
            best, kept = rank, {key: env[key] for key in keys if env.get(key)}
            if best >= BEST:
                break
    return kept
