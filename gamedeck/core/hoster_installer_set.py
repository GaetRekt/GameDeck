"""The files of a game's own installer in a public folder that holds several.

Three Windows releases of one source lead to a folder
that holds a GOG installer in several files, and other installers beside it. Read on a console:

- Wildermyth: ``setup_wildermyth_<version>.exe`` and its ``…-1.bin`` (2.5 GB), two extensions
  (``setup_wildermyth_-_omenroad_<version>.exe``…), a checksum file;
- Roboquest: the installer, two ``.bin``, and ``setup_roboquest_soundtrack_<version>.exe``;
- Grim Dawn: 16 files — the game (one program, two ``.bin``) and eight extensions with their own ``.bin``.

GameDeck took one file of a folder or none: these three were refused with « plusieurs fichiers ». A GOG installer is
one program and numbered slices that carry its name; the game is the installer whose name goes straight from the
shared beginning to the version, an extension has its own name in between. That set is what is downloaded, the program
first; the extensions are left where they are. Whenever the folder does not read that way — two installers that could
be the game, a slice missing, a file of another kind — nothing is guessed and a person chooses, as before.
"""
import os
import re

MAX_SLICES = 40
_SLICE = re.compile(r'-(\d{1,2})\.bin$', re.I)


def _is_program(name):
    return name.casefold().endswith('.exe')


def _game(programs):
    """The installer that is the game among several of one folder, or None when that cannot be told."""
    if len(programs) == 1:
        return programs[0]
    names = [row['name'].casefold() for row in programs]
    shared = os.path.commonprefix(names)
    cut = max(shared.rfind('_'), shared.rfind('-'), shared.rfind(' ')) + 1
    if cut < 6:                                      # no beginning in common: not the installers of one game
        return None
    straight = [row for row, name in zip(programs, names) if name[cut:cut + 1].isdigit()]
    return straight[0] if len(straight) == 1 else None


def installer_set(files):
    """[program, slice 1, slice 2…] for the game's own installer, or None. ``files``: [{name, …}] of one folder,
    without the checksum and text files that sit beside a game."""
    rows = [row for row in files if isinstance(row, dict) and row.get('name')]
    programs = [row for row in rows if _is_program(row['name'])]
    if not programs or any(not (_is_program(row['name']) or _SLICE.search(row['name'])) for row in rows):
        return None                                  # something that is neither an installer nor a slice: a person chooses
    game = _game(programs)
    if game is None:
        return None
    stem = game['name'][:-4].casefold()
    slices = {}
    for row in rows:
        found = _SLICE.search(row['name'])
        if found and row['name'][:found.start()].casefold() == stem:
            slices[int(found.group(1))] = row
    if len(slices) > MAX_SLICES or sorted(slices) != list(range(1, len(slices) + 1)):
        return None                                  # a slice is missing or doubled: the installer would stop half-way
    owned = {id(row) for row in slices.values()}
    stems = [row['name'][:-4].casefold() for row in programs]
    for row in rows:                                 # every other slice must belong to another installer of the folder
        found = _SLICE.search(row['name'])
        if found and id(row) not in owned and row['name'][:found.start()].casefold() not in stems:
            return None
    return [game, *(slices[number] for number in sorted(slices))]


# Lovers in a Dangerous Spacetime's Mail Cloud folder held GOG's Linux installers in two
# versions (``gog_lovers_…_2.8.0.10.sh``, ``lovers_…_en_1_4_5_20412.sh``) and the macOS ones (``.pkg``), and was refused
# with « plusieurs fichiers ». When a folder holds only Linux installers (``.sh``) and macOS ones (``.pkg``, ``.dmg``),
# the macOS ones are left aside and the Linux installer of the highest version is taken; two at the same version, or a
# file of another kind, and a person still chooses.
_MAC = ('.pkg', '.dmg')
_VERSION = re.compile(r'(\d+(?:[._]\d+)+)')


def _version(name):
    found = _VERSION.findall(name)
    return tuple(int(x) for x in re.split(r'[._]', found[-1])) if found else ()


def linux_installer(files):
    """[the newest Linux installer] of a folder of Linux and macOS installers, or None."""
    rows = [row for row in files if isinstance(row, dict) and row.get('name')]
    linux = [row for row in rows if row['name'].casefold().endswith('.sh')]
    if not linux or any(not row['name'].casefold().endswith(('.sh',) + _MAC) for row in rows):
        return None
    ranked = sorted(linux, key=lambda row: _version(row['name']), reverse=True)
    if len(ranked) > 1 and _version(ranked[0]['name']) == _version(ranked[1]['name']):
        return None
    return [ranked[0]] if _version(ranked[0]['name']) or len(ranked) == 1 else None
