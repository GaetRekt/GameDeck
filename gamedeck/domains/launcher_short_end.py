"""A launcher's game that closes soon after its mode was chosen: it is said.

On a console, Call of Duty 4, started through its launcher, closed thirteen to twenty-one
seconds after « Multijoueur » — and nothing said so: the player was back on the game's page as if nothing had been
asked. The window of an abnormal stop (`crash_assist`) is for the games of the catalogue; a launcher's shortcut is not
one of them, and its program ends with code 0.

So, when the shortcut of a community launcher stops within forty-five seconds of the mode handed to it, the answer
given to the interface carries `launcher_end` — the title, the seconds, the mode — and the interface says it once, in
a notification. The time is counted from the mode chosen, not from the shortcut's start: the mode dialog may stay open
as long as the player likes. A launch given up at that dialog hands no mode: nothing is said. A player who quits the
game themselves within those seconds is told the same; the notification says « si tu ne l'as pas quitté toi-même ».
"""
import time

SOON = 45


def short_end(app, app_id, now=None):
    """What to say for this shortcut that has just stopped, or None."""
    try:
        from ..core.community_access import service_for
        found = service_for(app).context(app_id)
    except Exception:
        return None
    if not isinstance(found, dict) or found.get('found') is not True:
        return None
    played, base, launcher = found.get('mode_played'), found.get('base_game') or {}, found.get('launcher') or {}
    if not isinstance(played, dict) or type(played.get('requested_at')) is not int:
        return None
    lasted = int((now or time.time)()) - played['requested_at']
    if not 0 <= lasted <= SOON:
        return None
    title = ' · '.join(part for part in (str(base.get('title') or '')[:110], str(launcher.get('name') or '')[:40]) if part) or 'Jeu'
    return {'title': title, 'seconds': lasted, 'mode': str(played.get('label') or '')[:60], 'launcher': str(launcher.get('id') or '')[:40], 'at': played['requested_at']}


def with_short_end(app, app_id, result):
    """The answer of a stop, with `launcher_end` when there is something to say. Never raises."""
    try:
        ended = short_end(app, app_id)
    except Exception:
        ended = None
    if not ended:
        return result
    try:
        app.logs.add('warning', f"launcher: « {ended['title']} » fermé {ended['seconds']} s après le mode « {ended['mode'] or '?'} »")
    except Exception:
        pass
    return {**result, 'launcher_end': ended} if isinstance(result, dict) else {'ok': True, 'state': 'stopped', 'launcher_end': ended}
