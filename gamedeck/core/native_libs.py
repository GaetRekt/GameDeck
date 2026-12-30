"""The system libraries a native Linux game's program asks for and the system does not have.

APICO Linux 4.5.1: libraries bundled in its assets/libs were built against
libunistring.so.2, which the system lacks; both instances quit before the menu with exit code 0 and nothing said why.
After a native start that ended too soon, the crash window now names the libraries ldd cannot find for the game's
program. Nothing is changed: whether a bundled library may be preloaded instead is the game's own recipe.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path
from .i18n import tr

ELF = b'\x7fELF'
NOT_FOUND = re.compile(r'^\s*(\S+)\s*=>\s*not found\s*$', re.M)
LIMIT = 6


def is_elf(path) -> bool:
    try:
        with open(path, 'rb') as f:
            return f.read(4) == ELF
    except OSError:
        return False


def clean_env(environ=None) -> dict:
    """The environment a game started by Steam sees: not Decky's bundled libraries, no preload, plain messages."""
    env = dict(os.environ if environ is None else environ)
    if 'LD_LIBRARY_PATH_ORIG' in env:
        env['LD_LIBRARY_PATH'] = env['LD_LIBRARY_PATH_ORIG']
    else:
        env.pop('LD_LIBRARY_PATH', None)
    env.pop('LD_PRELOAD', None)
    env['LC_ALL'] = 'C'
    return env


def programs(path: Path) -> list[Path]:
    """The ELF programs to look at: the game's own when it is one; for a start script (GOG's start.sh), the two biggest
    ELF programs beside it or one folder below — not its shared libraries."""
    if is_elf(path):
        return [path]
    found = []
    try:
        folders = [path.parent, *(d for d in path.parent.iterdir() if d.is_dir() and not d.is_symlink())]
        for folder in folders:
            try:
                entries = list(folder.iterdir())
            except OSError:
                continue
            found += [p for p in entries if p.is_file() and not p.is_symlink() and '.so' not in p.name
                      and os.access(p, os.X_OK) and is_elf(p)]
        return sorted(found, key=lambda p: -p.stat().st_size)[:2]
    except OSError:
        return []


def missing(exe, run=subprocess.run, which=shutil.which, environ=None) -> list[str]:
    """Up to LIMIT library names ldd reports « not found » for the game's program(s); [] when it cannot tell."""
    path = Path(str(exe or '')).expanduser()
    if not str(exe or '') or not path.is_file():
        return []
    targets = programs(path)
    ldd = which('ldd') if targets else None
    if not ldd:
        return []
    names = set()
    for target in targets:
        try:
            out = run([ldd, str(target)], cwd=str(target.parent), env=clean_env(environ), capture_output=True, text=True, timeout=5)
        except (OSError, subprocess.SubprocessError, ValueError):
            continue
        names.update(NOT_FOUND.findall(getattr(out, 'stdout', '') or ''))
    return sorted(names)[:LIMIT]


def hint(game, **kw) -> str:
    """One sentence for the crash window of a native game, '' when nothing is missing or the game is not native."""
    game = game if isinstance(game, dict) else {}
    if str(game.get('runner') or 'native') != 'native':
        return ''
    names = missing(game.get('executable'), **kw)
    if not names:
        return ''
    return tr(f"Bibliothèques absentes du système, d'après ldd sur le programme du jeu : {', '.join(names)}. "
              "Un jeu Linux qui ne les trouve pas peut se fermer avant son menu sans rien afficher.",
              f"Libraries missing from the system, according to ldd on the game's program: {', '.join(names)}. "
              "A Linux game that cannot find them may close before its menu without showing anything.")
