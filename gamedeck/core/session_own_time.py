"""The time a session spent in the game itself, without the components installed before its first launch.

Seen on a console: the first launch of Call of Duty: Modern Warfare 2 installed nine
bundled Windows components for four minutes, then the game stopped two seconds after it started, code 173. The
launcher counts a session from its own start, components included: 244 seconds, « long enough to have been played ».
So no « arrêt anormal » window was shown, that exit code became the game's habit — the next stops were no longer
failures — and a Proton would have been remembered as one the game was played with.

The helper that runs the components writes the time it finished in its marker, and keeps the times of the earlier
preparations (windows_deps.write_marker). When one of them falls inside a session, the session's own duration starts
there. Nothing is changed in what the launchers write:
the correction is made when the end of a session is read, so the launchers already on a console are covered too.
"""


def components_end(home, game_id):
    """When the components of this game were finished: the times kept in its marker, oldest first (may be empty)."""
    if not game_id:
        return []
    try:
        from .windows_deps import read_marker
        marker = read_marker(home, game_id)
        rows = (marker.get('ats') if isinstance(marker.get('ats'), list) else []) + [marker.get('at')]
        return sorted({int(at) for at in rows if isinstance(at, (int, float)) and not isinstance(at, bool) and at > 0})[-9:]
    except Exception:
        return []


def own_duration(started, ended, duration, prepared):
    """`duration`, or the seconds from the end of the components to the end of the session when they ran in it.
    `prepared` is one time or several: the latest one inside the session counts."""
    try:
        started, ended, duration = int(started), int(ended), max(0, int(duration))
        times = [int(at) for at in (prepared if isinstance(prepared, (list, tuple)) else [prepared])]
    except (TypeError, ValueError):
        return 0
    inside = [at for at in times if started > 0 and started < at <= ended]
    return min(duration, ended - max(inside)) if inside else duration
