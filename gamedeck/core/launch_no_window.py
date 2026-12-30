"""A game that runs for minutes without opening a window is told, with the state of its process.

Orcs Must Die! Deathtrap · Online-Fix started from its shortcut;
``OMDDSteam-Win64-Shipping.exe`` stayed over five minutes waiting (``poll_schedule_timeout``, 4 % CPU, 730 Mo) with no
window and no log, behind Steam's loading screen; its ``OnlineFix.ini`` has an ``[EOSAuthWrapper]`` section. Remnant stayed the same way at 100 % of a core. Nothing told the player the game would never show.

The launcher's watcher (fix_credits_close) already lists the top-level windows every two seconds for a shortcut launch. When none of this launch's windows has been shown ``AFTER`` seconds after the start, it calls ``look`` once:
one reading of this launch's processes. The heaviest one (resident memory) is taken for the game; while the helper
that installs a game's components (``gamedeck_launch.py``) still runs, or while that process is younger than ``AFTER``,
nothing is said and it looks again later. Otherwise one line goes to the watcher's log and ``MARK`` to the file the
Epic card reads (``GD_SIGN_IN``), when no Epic sign-in was handed there. Only the short process name is kept, never its
arguments.

Standalone on purpose: the watcher runs it with ``python3 -I``, without GameDeck.
"""
import os

AFTER = 180
RETRY = 30
MARK = 'window:none'
HELPER = b'gamedeck_launch.py'


def _stat(pid, proc):
    with open(f'{proc}/{pid}/stat', 'rb') as f:
        raw = f.read(4096).decode(errors='replace')
    rest = raw[raw.rindex(')') + 2:].split()
    # fields 3 (state), 14+15 (utime, stime), 22 (starttime), 24 (rss, in pages)
    return ' '.join(raw[raw.index('(') + 1:raw.rindex(')')].split())[:32] or '?', rest[0], int(rest[11]) + int(rest[12]), int(rest[19]), int(rest[21])


def _small(path, limit=4096):
    try:
        with open(path, 'rb') as f:
            return f.read(limit)
    except OSError:
        return b''


def look(pids, proc='/proc', me=None, ticks=None, page=None):
    """The state of this launch's heaviest process when it has run ``AFTER`` seconds and no component is being
    installed: {'pid', 'name', 'state', 'wchan', 'rss_mb', 'cpu_pct', 'age_s'}; else the seconds to wait before looking
    again."""
    me = os.getpid() if me is None else me
    ticks = ticks or os.sysconf('SC_CLK_TCK') or 100
    page = page or os.sysconf('SC_PAGE_SIZE') or 4096
    best = None
    for pid in list(pids)[:400]:
        if pid == me:
            continue
        if HELPER in _small(f'{proc}/{pid}/cmdline'):
            return RETRY
        try:
            name, state, cpu, start, rss = _stat(pid, proc)
        except (OSError, ValueError, IndexError):
            continue
        if best is None or rss > best[4]:
            best = (pid, name, state, cpu, rss, start)
    try:
        uptime = float(_small(f'{proc}/uptime', 128).split()[0])
    except (ValueError, IndexError):
        return RETRY
    if best is None:
        return RETRY
    pid, name, state, cpu, rss, start = best
    age = uptime - start / ticks
    if age < AFTER:
        return max(RETRY, int(AFTER - age) + 1)
    wchan = _small(f'{proc}/{pid}/wchan', 128).decode(errors='replace').strip()
    return {'pid': pid, 'name': name, 'state': state, 'wchan': wchan if wchan not in ('', '0') else '-',
            'rss_mb': int(rss * page / 1048576), 'cpu_pct': int(round(100 * cpu / ticks / age)) if age > 0 else 0,
            'age_s': int(age)}


def line(state):
    """The watcher's log line for a launch without a window."""
    return (f'no-window\t{state["age_s"]}s\t{state["name"]}\tpid {state["pid"]}\tstate {state["state"]}'
            f'\twchan {state["wchan"]}\trss {state["rss_mb"]}M\tcpu {state["cpu_pct"]}%')


__all__ = ['AFTER', 'MARK', 'RETRY', 'line', 'look']
