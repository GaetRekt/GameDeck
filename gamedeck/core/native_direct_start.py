"""A native game is started by itself, not through a settings window that needs a mouse.

a console, Trine 2 for Linux (GOG): ``start.sh`` runs ``game/trine2.sh``, which opens a settings
window (``bin/trine2_linux_launcher_32bit``) in the background and returns 0. That window asks for libpng12 and
GTK 2 in 32 bits, which CachyOS does not have; with them it would still wait for a click on « Play ». Nothing ever
showed in Game mode, and the launch was counted as a session of zero seconds.

The game ships its own way to start without that window — ``bin/<name>_bin_starter.sh``, which the window itself
calls, to be run from ``game/``. When GameDeck finds that layout it writes one script of its own beside the game's
(``gamedeck-start.sh``) and starts the game with it. Nothing of the game is modified, and its own ``start.sh`` stays.

The starter leaves the game in the background and returns; GameDeck's script then stays for as long as a program of
the game's folder runs, so that Steam and GameDeck see one session of the real length.

The starter asks ``xwininfo`` for the size of the screen. CachyOS does not install it: the game then drew 1280x720 in
the corner of a 1920x1080 screen. When the tool is absent the script lends the starter one that answers with the
size ``xdpyinfo`` or ``xrandr`` gives, for the time of the start, and removes it. Seen on a console: title screen in full screen, menus driven with the controller, nothing left running after Steam closes it.
"""
from __future__ import annotations

import os
import re
import shlex
from pathlib import Path

NAME = 'gamedeck-start.sh'
MARK = '# GameDeck: direct start'
_STARTER = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]{0,60}_bin_starter\.sh$')


def _starter(install_dir):
    """The one starter of the game, when it also ships the settings window it replaces."""
    folder = Path(install_dir) / 'game' / 'bin'
    try:
        entries = [p for p in folder.iterdir() if p.is_file() and not p.is_symlink()]
    except OSError:
        return None
    starters = [p for p in entries if _STARTER.match(p.name)]
    window = any('launcher' in p.name.lower() and not p.name.endswith('.sh') for p in entries)
    return starters[0] if len(starters) == 1 and window else None


def script_text(starter_name):
    quoted = shlex.quote('./bin/' + starter_name)
    return f"""#!/bin/sh
{MARK} (written by GameDeck, not a file of the game).
# The game's own start opens a settings window that needs a mouse; this starts the game itself.
cd "$(dirname "$0")/game" || exit 1
here=$(pwd -P)
shim=
if ! command -v xwininfo >/dev/null 2>&1; then
  # The starter asks xwininfo for the size of the screen; without that tool the game draws 1280x720 in a corner.
  size=$(xdpyinfo 2>/dev/null | sed -n 's/^ *dimensions: *\\([0-9][0-9]*\\)x\\([0-9][0-9]*\\) .*/\\1 \\2/p' | head -n 1)
  [ -n "$size" ] || size=$(xrandr 2>/dev/null | sed -n 's/^ *\\([0-9][0-9]*\\)x\\([0-9][0-9]*\\) .*[*].*/\\1 \\2/p' | head -n 1)
  if [ -n "$size" ] && shim=$(mktemp -d); then
    printf '#!/bin/sh\\necho "  Width: %s"\\necho "  Height: %s"\\n' "${{size% *}}" "${{size#* }}" > "$shim/xwininfo"
    chmod 755 "$shim/xwininfo"
    PATH="$shim:$PATH"; export PATH
  fi
fi
{quoted} "$@"; code=$?
[ -z "$shim" ] || rm -rf "$shim"
[ "$code" = 0 ] || exit "$code"
# The starter leaves the game in the background: stay while a program of this folder runs.
sleep 3
while :; do
  pid=
  for p in /proc/[0-9]*; do
    case "$(readlink "$p/exe" 2>/dev/null)" in "$here"/*) pid=${{p#/proc/}}; break ;; esac
  done
  [ -n "$pid" ] || break
  while [ -d "/proc/$pid" ]; do sleep 2; done
done
"""


def direct_start(install_dir):
    """Path of the script GameDeck starts instead of the game's own ``start.sh``, or None when there is no reason to."""
    starter = _starter(install_dir)
    if starter is None:
        return None
    target = Path(install_dir) / NAME
    try:
        if target.is_symlink() or (target.exists() and MARK not in target.read_text(encoding='utf-8', errors='replace')[:400]):
            return None  # A file of that name that is not GameDeck's: left alone, the game starts as it says.
        target.write_text(script_text(starter.name), encoding='utf-8')
        os.chmod(target, 0o755)
        owner = os.stat(install_dir)
        if (owner.st_uid, owner.st_gid) != (os.geteuid(), os.getegid()):
            os.chown(target, owner.st_uid, owner.st_gid)  # The backend runs as root; the file belongs with the game.
        os.chmod(starter, os.stat(starter).st_mode | 0o111)
    except OSError:
        return None
    return target
