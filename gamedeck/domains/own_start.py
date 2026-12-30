"""Whether a game's own « Jouer » can start it — for the games that only start by their launcher.

Seen on a console: the « Jouer » of Call of Duty: Modern Warfare 2, Modern Warfare 3,
Black Ops and Black Ops II stops within three seconds (codes 173 and 53) whatever the Proton; they start by
Plutonium or CB Launcher: for such a game, « Jouer » goes straight through its launcher.

Nothing is listed beforehand: a game's own start is known to fail when its sessions say so — it stopped with an error
before it could be played, and was never played by its own program. The end of each session keeps that in the
library (`own_start`: « failed » or « played »); for a game whose sessions ended before this was kept, the launch
history is read. A session that is played later takes the game back to its own « Jouer ».
"""
PLAYED = 60


def note(app, game, exact, failed):
    """Called at the end of a session GameDeck measured. Never raises."""
    try:
        if not isinstance(game, dict) or not game.get('id') or not exact:
            return
        took = int(exact.get('duration') or 0)
        now = 'played' if took >= PLAYED else 'failed' if failed else ''
        if now and game.get('own_start') != now:
            app.library.merge(game['id'], {'own_start': now})
    except Exception:
        return


def fails(app, game):
    """True when this game's own program is known not to start it."""
    try:
        if not isinstance(game, dict) or not game.get('id'):
            return False
        if game.get('own_start') in ('failed', 'played'):
            return game['own_start'] == 'failed'
        history = getattr(getattr(app, 'steam', None), 'launch_diagnostics', None)
        if not callable(history):
            return False
        from ..core.session_own_time import components_end, own_duration
        prepared = components_end(app.home, game['id']) if getattr(app, 'home', None) else []
        failed = False
        for row in history(500) or []:
            if row.get('event') != 'end' or row.get('game_id') != game['id']:
                continue
            ts, took, code = int(row.get('ts') or 0), int(row.get('duration') or 0), int(row.get('exit_code') or 0)
            if own_duration(ts - took, ts, took, prepared) >= PLAYED:
                return False
            failed = failed or code != 0
        return failed
    except Exception:
        return False
