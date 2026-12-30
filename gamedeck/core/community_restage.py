"""Wrappers of community clients written before a wrapper rule existed are rewritten once at startup.

So is a wrapper that still carries a rule since taken back: an earlier version gave CB Launcher's wrapper `_gd_launcher_glx`
(Mesa's GLX on NVIDIA's own driver under gamescope). Tried on a console, it was never set
there — that session already names its GLX library — and the stop it was written for came from the machine itself
(its NVIDIA driver could not allocate memory: `NVRM … NV_ERR_NO_MEMORY`). The rule is removed from those wrappers.

They are not library games: the startup reconcile that restages a library wrapper never met them
(22 library wrappers received the stray-board rule, the six Plutonium and
CB Launcher ones did not). Same test, same staging as « Vérifier le raccourci »; nothing is created
for an association that has no wrapper or no Steam shortcut yet.
"""
from pathlib import Path
import re

from .wrapper_rules import current as carries_the_rules

TAKEN_BACK=('_gd_launcher_glx',)


def restage_stale(app):
    current=lambda text,row:carries_the_rules(text) and not any(mark in text for mark in TAKEN_BACK)
    """Number of community wrappers rewritten."""
    from .community_access import service_for
    try:service=service_for(app)
    except ValueError:return 0
    with service.lock:state=dict(service.cb._state())
    done=0
    for pid,row in list(state.items())[:64]:
        if not isinstance(pid,str) or not re.fullmatch(r'community-[0-9a-f]{24}',pid) or not isinstance(row,dict):continue
        path=Path(app.steam.launcher_dir)/(pid+'.sh')
        try:
            if path.is_symlink() or not path.is_file() or current(path.read_text(encoding='utf-8',errors='replace'),row):continue
            accounts=sorted(int(key) for key in (row.get('shortcuts') or {}) if isinstance(key,str) and key.isdigit())
            if not accounts:continue
            service.payload(pid,accounts[0])
            done+=current(path.read_text(encoding='utf-8',errors='replace'),row)
        except (OSError,ValueError,TypeError,KeyError):continue  # an association to reconfigure says so in its own screen
    return done
