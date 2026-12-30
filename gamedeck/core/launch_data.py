"""An Online-Fix package that names its own entry in ``launch_data.of`` is started through it.

Vermintide 2 · Online-Fix: after extraction the player was asked
to choose between ``Launcher.exe``, ``binaries/vermintide2.exe`` and ``binaries_dx12/vermintide2_dx12.exe`` (70 each).
The package carries ``launch_data.of``: ``launcher\\Launcher.exe --bundle-dir ..\\bundle`` — the entry the fix was made
for (Fatshark's launcher, where the official or « modded » realm is chosen).

When such a file names a program the analysis found, that program is the recommended, certain choice (as a recipe's
entry is) and the choice says why. A file that names nothing present is ignored.

The arguments the file gives its program are passed too. In an earlier version an installed game had no field for launch
arguments of its own, so a program named *with* arguments (Vermintide 2's ``--bundle-dir ..\\bundle``) was only pointed
out. Now ``stamp`` keeps them on the installed game (``launch_data_arguments``) when the file names the program the game
starts, and the launcher script and the launch descriptor put them after the program (``arguments``).
"""
import os
import re
from pathlib import Path
from .i18n import tr

NAME = 'launch_data.of'
MAX_BYTES = 64 * 1024
PROGRAMS = {'windows-executable', 'native-executable', 'portable', 'script'}
BOOST = 1000
NOTE = 'Programme désigné par launch_data.of (Online-Fix)'
NOTE_ARGS = 'Programme désigné par launch_data.of (Online-Fix), lancé avec ses arguments « {} »'
NOTE_EN = 'Program named by launch_data.of (Online-Fix)'
NOTE_ARGS_EN = 'Program named by launch_data.of (Online-Fix), started with its arguments « {} »'
MAX_DEPTH = 4          # stamp: how deep below the game's folder the file is looked for
MAX_ENTRIES = 6000
_EXE = re.compile(r'(?i)^(.+?\.exe)(?=\s|$)')
_ARG = re.compile(r'"([^"]*)"|(\S+)')


def _text(raw):
    if raw.startswith((b'\xff\xfe', b'\xfe\xff')):
        return raw.decode('utf-16', errors='replace')
    if raw.startswith(b'\xef\xbb\xbf'):
        return raw[3:].decode('utf-8', errors='replace')
    if len(raw) >= 4 and raw[1:2] == b'\0' and raw[3:4] == b'\0':
        return raw.decode('utf-16-le', errors='replace')   # UTF-16 written without its mark
    return raw.decode('utf-8', errors='replace')


def parse(raw):
    """``(program, [arguments])`` from the file's bytes: its first line, the program first (quoted or up to ``.exe``)."""
    text = _text(raw if isinstance(raw, bytes) else str(raw or '').encode('utf-8')).replace('\0', '').replace('\ufeff', '')
    line = next((x.strip() for x in text.splitlines() if x.strip()), '')
    if not line:
        return None
    if line.startswith('"'):
        end = line.find('"', 1)
        if end <= 1:
            return None
        program, rest = line[1:end], line[end + 1:]
    else:
        found = _EXE.match(line)
        program, rest = (found.group(1), line[found.end():]) if found else (line.split(None, 1) + [''])[:2]
    program = program.strip().replace('\\', '/')
    while program.startswith('./'):
        program = program[2:]
    if not program or program.startswith('/') or ':' in program:
        return None
    arguments = [quoted or bare for quoted, bare in _ARG.findall(rest)][:32]
    return program, [str(a)[:400] for a in arguments]


def _read(path):
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_BYTES:
            return None
        return parse(path.read_bytes())
    except OSError:
        return None


def _key(path):
    return os.path.normcase(os.path.normpath(str(path))).casefold()


def mark(rows, files, base):
    """Make the program ``launch_data.of`` names the recommended, certain choice. Returns that row or None.

    ``files`` are the paths the analysis walked (shallow first); the program is looked for beside the file, then in
    each folder above it up to ``base`` (the game's root may sit below the analysed one). Nothing changes when a recipe
    already chose, or when no such file names a program among ``rows``."""
    if any(row.get('recipe_match') for row in rows):
        return None
    programs = {_key(row['path']): row for row in rows
                if row.get('kind') in PROGRAMS and row.get('installable') is not False and isinstance(row.get('path'), str)}
    for found in (Path(p) for p in files if Path(p).name.casefold() == NAME):
        parsed = _read(found)
        if not parsed:
            continue
        program, arguments = parsed
        top = Path(base)
        places = [found.parent, *[up for up in found.parent.parents if top == up or top in up.parents]]
        for place in places:   # beside the file first, then each folder above it up to the analysed root
            row = programs.get(_key(place / program))
            if row is not None:
                row.update(launch_data=True, launch_data_arguments=arguments)
                row['score'] += BOOST
                row['recipe_match'] = True
                row.setdefault('selection_note', tr(NOTE_ARGS, NOTE_ARGS_EN).format(' '.join(arguments)) if arguments else tr(NOTE, NOTE_EN))
                return row
    return None


def _files(root):
    """``launch_data.of`` files below ``root``, shallow first, within MAX_DEPTH and MAX_ENTRIES; links are not followed."""
    found, seen, level = [], 0, [root]
    for _depth in range(MAX_DEPTH + 1):
        below = []
        for folder in level:
            try:
                entries = sorted(os.scandir(folder), key=lambda e: e.name.casefold())
            except OSError:
                continue
            for entry in entries:
                seen += 1
                if seen > MAX_ENTRIES:
                    return found
                if entry.is_symlink():
                    continue
                if entry.is_dir(follow_symlinks=False):
                    below.append(Path(entry.path))
                elif entry.name.casefold() == NAME:
                    found.append(Path(entry.path))
        level = below
    return found


def stamp(game, logs=None):
    """Keep on an installed game the arguments its package's ``launch_data.of`` gives the program the game starts
    (``launch_data_arguments``); drop that key when no such file names it. Linux games and links are left alone."""
    if not isinstance(game, dict):
        return game
    exe, root = str(game.get('executable') or ''), str(game.get('install_dir') or '')
    game.pop('launch_data_arguments', None)
    if not exe.casefold().endswith('.exe') or not root or not Path(root).is_dir() or Path(root).is_symlink():
        return game
    target, top = _key(exe), Path(root)
    for found in _files(top):
        parsed = _read(found)
        if not parsed:
            continue
        program, arguments = parsed
        places = [found.parent, *[up for up in found.parent.parents if top == up or top in up.parents]]
        if any(_key(place / program) == target for place in places):
            if arguments:
                game['launch_data_arguments'] = list(arguments)
                if logs is not None:
                    logs.add('info', f"launch_data.of : {Path(exe).name} lancé avec « {' '.join(arguments)} »")
            return game
    return game


def arguments(game):
    """What GameDeck puts after the game's program: the package's own arguments, then the Unreal language."""
    from .game_language_unreal import culture_arguments
    kept = game.get('launch_data_arguments') if isinstance(game, dict) else None
    own = [str(a)[:400] for a in kept[:32]] if isinstance(kept, list) else []
    return (*own, *culture_arguments(game))


__all__ = ['BOOST', 'NAME', 'NOTE', 'NOTE_ARGS', 'arguments', 'mark', 'parse', 'stamp']
