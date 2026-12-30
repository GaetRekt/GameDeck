"""The program a game's installer points its shortcuts to is the game.

A setup knows which of its programs is the game: it puts a shortcut to it in the Start Menu (Inno's [Icons]) or on the
desktop. GameDeck now lets an Inno setup create its Start Menu shortcuts in the game's own Wine prefix (no ``/NOICONS``;
``winemenubuilder`` stays off, so nothing reaches the console's menus), reads the targets of the ``.lnk`` files there
and of the prefix's desktops, and gives the program they lead to the strongest rule of the choice (launcher_choice).
Every other program stays in the list the player may be shown.

Method of SkullKey's ``disks_exe.py`` (BSD-3-Clause, notice in THIRD_PARTY_NOTICES.md): a target is found as an
``X:\\…\\name.exe`` text in the shortcut, first in UTF-16, then in Latin-1; it is resolved without regard to case.
Bounded: 64 KiB read per ``.lnk``, 400 shortcuts, no link followed, nothing outside the game's folder kept.

The rest of SkullKey's method. The ``.exe`` files of the game's folder (where ``/DIR=`` puts
the game; SkullKey lists the prefix, where its setups install) are listed before the setup runs and after it: a program the setup did not write (left by an earlier copy, shipped beside the
setup) falls behind the ones it wrote. And a helper is told by its words, not by a piece of a word: « Crash Bandicoot »,
« Updated Reality » are games; « UnityCrashHandler64 », « unins000 », « vc_redist.x64 », « Updater » are not.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

MAX_BYTES = 64 * 1024
MAX_LINKS = 400
DECLARED = 100
MAX_SNAPSHOT = 60_000
WRITTEN_GAP = 25
# setups, uninstallers, redistributables, crash reporters, updaters: never what a shortcut makes the game — told by whole
# words of the name (« UnityCrashHandler64 » is crash + handler; « CrashBandicoot » is crash + bandicoot, a game)
_WORDS = re.compile(r'[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+')
_HELPER_WORDS = {'setup', 'uninstall', 'uninstaller', 'uninst', 'vcredist', 'redist', 'dxsetup', 'dxwebsetup', 'update',
                 'updater', 'autoupdate', 'autoupdater', 'crashreporter', 'crashhandler', 'crashpad', 'crashsender',
                 'crashreport', 'crashdump', 'bugreporter'}
_CRASH_COMPANIONS = {'reporter', 'report', 'handler', 'sender', 'dump', 'pad', 'uploader', 'monitor'}


def not_game(stem: str) -> bool:
    """A setup, an uninstaller, a redistributable, a crash reporter or an updater, by the whole words of its name."""
    words = [w.lower() for w in _WORDS.findall(str(stem or '')) if not w.isdigit()]
    if not words:
        return False
    if re.fullmatch(r'unins\d*', words[0]) or any(w in _HELPER_WORDS for w in words):
        return True
    return any(a == 'crash' and b in _CRASH_COMPANIONS for a, b in zip(words, words[1:]))
# The words of a program that is not the game itself but a tool beside it (the list
# the analyser and the recovery of a program used as pieces of words: « Dispatch » held « patch », « Observer » « server »,
# « Crash Bandicoot » « crash », « Updated Reality » « update »)
_TOOL_WORDS = {'update', 'updater', 'autoupdater', 'patch', 'patcher', 'report', 'reporter', 'config', 'configuration', 'settings',
               'prelaunch', 'prelauncher', 'benchmark', 'dedicated', 'server', 'editor', 'modtool', 'helper', 'notification', 'notifications',
               'anticheat', 'battleye'}
# the same tools written as one word (« launcherhelper », « BattlEye », « EasyAntiCheat », « UnityCrashHandler64 »)
_TOOL_NAMES = ('crashhandler', 'crashreporter', 'crashreport', 'crashsender', 'crashdump', 'crashpad', 'autoupdater',
               'launcherhelper', 'cefprocess', 'anticheat', 'battleye', 'dedicatedserver', 'benchmark', 'modtool',
               'prelauncher',   # CD Projekt's « REDprelauncher » (words « RE », « Dprelauncher »)
               'texmod', 'reshade', 'modmanager', 'modloader', 'dxvkconfig')   # A mod or a shader tool, never the game


def tool_program(stem: str) -> bool:
    """A program beside the game (an updater, a patcher, a crash reporter, a dedicated server, an editor, a benchmark, an
    anti-cheat…), told by the whole words of its name or a tool's own name, never by a piece of a word."""
    if not_game(stem):
        return True
    words = [w.lower() for w in _WORDS.findall(str(stem or '')) if not w.isdigit()]
    if any(w in _TOOL_WORDS for w in words):
        return True
    joined = ''.join(words)
    return any(name in joined for name in _TOOL_NAMES)


_PATH_U16 = re.compile(r'([A-Za-z]:\\(?:[^\x00-\x1f<>"|?*]{1,240}\\)*[^\x00-\x1f<>"|?*\\]{1,120}\.exe)', re.I)
_PLACES = ('drive_c/ProgramData/Microsoft/Windows/Start Menu', 'drive_c/users/*/AppData/Roaming/Microsoft/Windows/Start Menu',
           'drive_c/users/*/Desktop', 'drive_c/users/Public/Desktop')


def targets(data: bytes) -> list[str]:
    """The ``X:\\…\\.exe`` paths a shortcut's bytes name (UTF-16 text first, then Latin-1), in order, without repeats."""
    out = []
    for text in (data.decode('utf-16-le', 'ignore'), data.decode('latin-1', 'ignore')):
        for m in _PATH_U16.finditer(text):
            p = m.group(1)
            if p not in out:
                out.append(p)
    return out


def _casefold_resolve(base: Path, parts: list[str]):
    """``base/parts…`` found whatever the case of each part (Windows paths), without following a link; None if absent."""
    here = base
    for part in parts:
        if part in ('', '.', '..'):
            return None
        exact = here / part
        if exact.exists() and not exact.is_symlink():
            here = exact
            continue
        try:
            found = next((e for e in os.scandir(here) if e.name.casefold() == part.casefold() and not e.is_symlink()), None)
        except OSError:
            return None
        if found is None:
            return None
        here = Path(found.path)
    return here


def to_linux(win: str, prefix: Path):
    """A Windows path of the prefix (``C:`` its drive_c, ``Z:`` the console's root) as a file of the console, or None."""
    drive, rest = win[0].lower(), [p for p in win[2:].split('\\') if p]
    if drive == 'c':
        return _casefold_resolve(prefix / 'drive_c', rest)
    if drive == 'z':
        return _casefold_resolve(Path('/'), rest)
    return None


def _links(prefix: Path):
    seen = 0
    for place in _PLACES:
        for root in sorted(prefix.glob(place)):
            for here, dirs, files in os.walk(root, followlinks=False):
                for name in files:
                    if name.lower().endswith('.lnk'):
                        seen += 1
                        if seen > MAX_LINKS:
                            return
                        yield Path(here) / name


def declared_programs(prefix, destination) -> list[str]:
    """The programs inside ``destination`` that the shortcuts of ``prefix`` lead to (absolute, real paths)."""
    try:
        prefix, dest = Path(prefix), Path(destination).resolve()
    except (OSError, TypeError, ValueError):
        return []
    if not str(prefix) or not prefix.is_dir() or not dest.is_dir():
        return []
    out = []
    for link in _links(prefix):
        try:
            if link.is_symlink():
                continue
            with open(link, 'rb') as handle:
                data = handle.read(MAX_BYTES)
        except OSError:
            continue
        for win in targets(data):
            path = to_linux(win, prefix)
            if path is None or not path.is_file() or not_game(path.stem):
                continue
            real = path.resolve()
            if (real == dest or dest in real.parents) and str(real) not in out:
                out.append(str(real))
    return out[:8]


def prefer_declared(rows, prefix, destination):
    """Raises the programs the installer's shortcuts lead to above every other (``DECLARED``); returns them. In place,
    the rows sorted again by score; nothing removed."""
    declared = set(declared_programs(prefix, destination)) if prefix else set()
    if not declared:
        return []
    hit = []
    for row in rows:
        try:
            real = str(Path(row.get('path') or '').resolve())
        except (OSError, ValueError):
            continue
        if real in declared:
            row['score'] = int(row.get('score') or 0) + DECLARED
            row['declared_by_shortcut'] = True
            hit.append(real)
    rows.sort(key=lambda row: -int(row.get('score') or 0))
    return hit


def exe_snapshot(*roots, limit=MAX_SNAPSHOT) -> dict:
    """The ``.exe`` files under ``roots`` (a prefix's ``drive_c/windows`` apart), as {real path: (size, mtime_ns)}; no link
    followed; at most ``limit`` entries looked at."""
    out, seen = {}, 0
    for root in roots:
        try:
            root = Path(root)
        except TypeError:
            continue
        if not str(root) or not root.is_dir() or root.is_symlink():
            continue
        for here, dirs, files in os.walk(root, followlinks=False):
            if Path(here).name == 'drive_c':
                dirs[:] = [d for d in dirs if d.lower() != 'windows']
            for name in files:
                seen += 1
                if seen > limit:
                    return out
                if not name.lower().endswith('.exe'):
                    continue
                path = Path(here) / name
                try:
                    st = path.stat(follow_symlinks=False)
                except OSError:
                    continue
                if not path.is_symlink():
                    out[str(path.resolve())] = (st.st_size, st.st_mtime_ns)
    return out


def written_since(before: dict, *roots) -> set:
    """The programs under ``roots`` that are new or changed since ``before`` (``exe_snapshot``)."""
    after = exe_snapshot(*roots)
    return {path for path, facts in after.items() if before.get(path) != facts}


def prefer_written(rows, before, destination) -> list:
    """Puts the programs the setup wrote ahead of the ones it found there (``WRITTEN_GAP`` less); nothing removed. Returns
    the written programs among ``rows``; nothing changes when the setup wrote none of them (an update in place, say)."""
    if before is None:
        return []
    written = written_since(before, destination)
    hit = []
    for row in rows:
        try:
            real = str(Path(row.get('path') or '').resolve())
        except (OSError, ValueError):
            continue
        row['written_by_setup'] = real in written
        if row['written_by_setup']:
            hit.append(real)
    if not hit:
        for row in rows:
            row.pop('written_by_setup', None)
        return []
    for row in rows:
        if not row['written_by_setup']:
            row['score'] = int(row.get('score') or 0) - WRITTEN_GAP
    rows.sort(key=lambda row: -int(row.get('score') or 0))
    return hit
