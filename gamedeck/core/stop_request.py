"""A stop someone asked for is not a failed start.

The FriendShip: its Epic login window was closed on purpose after 58 s (an administrative SIGTERM). GameDeck read a
non-zero end before a minute of play, noted GE-Proton 11 as a generation that does not start the game, and moved the
next start to UMU-Proton 10. A program that stops a game on purpose (SplitDeck, a test) now says so first: it creates
`~/Games/GameDeck/Runtime/stop-<key>.requested` (the path is in the launch descriptor, `stop_request_file`). A start
that ends within a minute of that file is not judged: nothing is learnt from it and no « arrêt anormal » window opens.
The file is removed once read. Nothing else is read from it.
"""
import time
from pathlib import Path

WINDOW = 60


def path(home, key):
    return Path(home) / 'Games/GameDeck/Runtime' / f'stop-{key}.requested'


def requested(home, key, started, ended, now=time.time):
    """True when a stop was announced for this start; the announcement is used once."""
    target = path(home, key)
    try:
        if target.is_symlink() or not target.is_file():
            return False
        when = target.stat().st_mtime
        target.unlink()
    except OSError:
        return False
    try:
        started, ended = int(started or 0), int(ended or now())
    except (TypeError, ValueError):
        return False
    return started - WINDOW <= when <= ended + WINDOW
