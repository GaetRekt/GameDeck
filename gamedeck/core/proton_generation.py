"""The Proton a game's multiplayer fix can start with.

Measured on a console. Castle Crashers 3.0 and Terraria 1.4.5.3 — two 32-bit games whose
Online-Fix library was built in 2025 — stop on a box « Initialization error 1 » with the Proton builds of generation 11
(GE-Proton11-12, Proton 11.0) and start with the two of generation 10 that were there (Proton 10.0, UMU-Proton-10.0-4),
in either of Proton 10's 32-bit modes. Castle Crashers 2.8, with the library of 2021, starts with generation 11, and so
do the 64-bit libraries of 2025 (Lethal Company), which carry the same sections.

The library says which it is in its own section table: the 32-bit ones that stop carry three protected sections or
more (`.of0 .of1 .of2`, `.ofme0 .ofme1 .ofme2`; a 64-bit one of 2026 already has a fourth, `.ofme3`); the ones of 2021
carry two. Nothing of the library is read beyond that table, and nothing is changed in it. It is looked for where the
saved profile found it, beside the program, and a few folders down (Move or Die keeps it in `Love/win/`).

What is not known beforehand is learnt from what happens (any game with a fix).
A game that carries a fix and stops before it could be played with the tool GameDeck chose has that generation noted
as one that does not start it; the next start takes another installed generation, an older one first. A generation
the game was played with is remembered and taken again. When every installed generation has failed, the default is
kept and the « arrêt anormal » window stays the place to choose.

A Proton game
without a fix learns as well, with more caution: nothing is known beforehand about it, and a game someone leaves
within a minute may end with a code that is not zero. Its tool is noted as one that does not start it only when it
stopped twice with that tool before it could be played, with no played session between; the first time is only kept
as a doubt (`once`), which a played session clears. A game that carries a fix still learns from the first stop: that one was measured.

So: when the tool a game would start with is the default one, and that default is not of a generation known to start
the game, another installed tool is used instead. A tool the player chose that is not the default is left alone. With
no fitting tool installed the game is started as before, and the « arrêt anormal » window says which Proton to add.
"""
import os
import re
import stat
import struct
from pathlib import Path
from .i18n import tr

PROTECTED, STOPPING = b'.of', 3      # three protected sections or more: the library Proton 11 does not start
LAST_STARTING = 10
HEAD, MAX_SECTIONS, MAX_ENTRIES, DEPTH = 4096, 32, 4096, 4
LIBRARY = 'onlinefix.dll'       # the 32-bit one; the 64-bit one is OnlineFix64.dll
PLAYED, MEMORY, REMEMBERED = 60, 'proton_starts', 8
MEASURED = ('umu', 'valve')     # the families seen to start the stopping library, in a build of generation 10
_NAMED = re.compile(r'(?<![a-z])(?:proton|experimental|cachyos|tkg|ge|wine)[-_ ]*(\d{1,2})(?!\d)', re.I)
ADVICE = ('Le correctif multijoueur 32 bits de ce jeu ne démarre pas avec Proton 11 et les suivants. Installer '
          '« Proton 10.0 » depuis la bibliothèque Steam (Outils) : GameDeck le prendra seul pour ce jeu.')
CHOSEN = ('Le Proton choisi pour ce jeu ne démarre pas son correctif multijoueur 32 bits. En choisir un de la '
          'génération 10 (« Proton 10.0 ») avec « Réessayer avec Proton… ».')
NEXT = 'Au prochain lancement de ce jeu, GameDeck prendra seul « {name} ».'
ADVICE_EN = ('The 32-bit multiplayer fix of this game does not start with Proton 11 and later. Install '
             '« Proton 10.0 » from your Steam library (Tools): GameDeck will pick it by itself for this game.')
CHOSEN_EN = ('The Proton chosen for this game does not start its 32-bit multiplayer fix. Choose one of '
             'generation 10 (« Proton 10.0 ») with « Try again with Proton… ».')
NEXT_EN = 'On the next launch of this game, GameDeck will pick « {name} » by itself.'
STEAM_TOOL = 3658110        # « Proton 10.0 » among Steam's tools, as a console's Steam names it


def _head(path, size=HEAD):
    try:
        if not stat.S_ISREG(os.lstat(path).st_mode):
            return b''
        with open(path, 'rb') as stream:
            return stream.read(size)
    except OSError:
        return b''


def fix_needs_older(path):
    """True for a 32-bit library with three protected sections or more: the kind Proton 11 does not start."""
    head = _head(path)
    try:
        if head[:2] != b'MZ':
            return False
        pe = struct.unpack_from('<I', head, 0x3c)[0]
        if head[pe:pe + 4] != b'PE\0\0':
            return False
        machine, count = struct.unpack_from('<HH', head, pe + 4)
        if machine != 0x14c:
            return False
        table = pe + 24 + struct.unpack_from('<H', head, pe + 20)[0]
    except struct.error:
        return False
    names = {head[table + 40 * index:table + 40 * index + 8].rstrip(b'\0') for index in range(min(count, MAX_SECTIONS))}
    return sum(1 for name in names if name.startswith(PROTECTED)) >= STOPPING


def fix_libraries(game):
    """Where the game's 32-bit fix library may be: where its saved profile found it, beside its program, and down to
    four folders below the game's own (bounded: a game of twelve thousand files is not walked whole)."""
    game = game if isinstance(game, dict) else {}
    out = []
    folders = [Path(str(raw)) for raw in (game.get('install_dir'),) if raw]
    if game.get('executable'):
        folders.append(Path(str(game.get('executable'))).parent)
    profile = game.get('onlinefix_profile') if isinstance(game.get('onlinefix_profile'), dict) else {}
    for marker in profile.get('markers') or []:
        if isinstance(marker, str) and marker.rsplit('/', 1)[-1].casefold() == LIBRARY and '..' not in marker.split('/'):
            out.extend(folder / marker for folder in folders[:1])
    seen, left = set(), MAX_ENTRIES
    queue = [(folder, 0) for folder in folders]
    while queue and left > 0:
        folder, depth = queue.pop(0)
        if str(folder) in seen:
            continue
        seen.add(str(folder))
        try:
            with os.scandir(folder) as entries:
                for entry in entries:
                    left -= 1
                    if left < 0:
                        break
                    if entry.name.casefold() == LIBRARY:
                        out.append(Path(entry.path))
                    elif depth < DEPTH and entry.is_dir(follow_symlinks=False):
                        queue.append((Path(entry.path), depth + 1))
        except OSError:
            continue
    return out


def carries_fix(game):
    """The game has a multiplayer fix GameDeck recognised, of either width."""
    profile = game.get('onlinefix_profile') if isinstance(game, dict) and isinstance(game.get('onlinefix_profile'), dict) else {}
    return bool(profile.get('detected')) or bool(fix_libraries(game))


def generation(tool):
    """8, 9, 10, 11… for a discovered tool, from its `version` file then its name; 0 when neither says."""
    tool = tool if isinstance(tool, dict) else {}
    for text in (_head(Path(str(tool.get('path') or '')) / 'version', 200).decode('utf-8', 'replace'), str(tool.get('name') or '')):
        found = _NAMED.search(text)
        if found:
            return int(found.group(1))
    return 0


def name_of(tool):
    return str(tool.get('name') or '') if isinstance(tool, dict) else ''


def family(tool):
    """« umu », « valve », « ge » or « other », from the folder's name. Measured on a console:
    of three tools of generation 10, UMU-Proton-10.0-4 and Steam's Proton 10.0 start Terraria and Castle Crashers 3.0;
    GE-Proton10-34 stops both in a few seconds, as every Proton 11 does. The generation alone does not tell."""
    name = name_of(tool).casefold()
    if 'umu' in name:
        return 'umu'
    if 'ge-proton' in name or 'proton-ge' in name or name.startswith('ge'):
        return 'ge'
    return 'valve' if name.startswith('proton ') else 'other'


def memory(game):
    """What the game's own starts taught: the tools (by name) that failed, and the one it was last played with."""
    raw = game.get(MEMORY) if isinstance(game, dict) and isinstance(game.get(MEMORY), dict) else {}
    failed = [n[:120] for n in raw.get('failed') or [] if isinstance(n, str) and n.strip()] if isinstance(raw.get('failed'), list) else []
    played = raw.get('played')[:120] if isinstance(raw.get('played'), str) and raw.get('played').strip() else ''
    return {'failed': failed[-REMEMBERED:], 'played': played if played not in failed else ''}


def doubted(game):
    """The tool (by name) a game without a fix stopped with once, before it could be played: not yet a failed one."""
    raw = game.get(MEMORY) if isinstance(game, dict) and isinstance(game.get(MEMORY), dict) else {}
    once = raw.get('once')
    return once[:120] if isinstance(once, str) and once.strip() and once[:120] not in memory(game)['failed'] else ''


def library_stops(game):
    """The game carries a 32-bit library of the kind that stops after generation 10."""
    return any(fix_needs_older(path) for path in fix_libraries(game))


def framework_stops(game):
    """The program the game starts with needs Microsoft's .NET Framework 4.8, which winetricks does not
    install with Wine 11 (« dotNetFx40 » → 67, « netfx_Core_x64.msi » → 1603 with GE-Proton11-12) and installs with UMU-Proton-10.0-4 (3 min 40 s there, about 9 min on a console). The prefix must be
    made by that generation too: Proton 10's Wine fails the same way in a prefix that Proton 11 created."""
    from .dotnet_framework import program_needs_framework
    return program_needs_framework(game.get('install_dir'), game.get('executable')) if isinstance(game, dict) else False


def needs_generation_10(game):
    return library_stops(game) or framework_stops(game)


def may_start(tool):
    """A tool of generation 10 or before: the only ones the stopping library was ever seen to start with."""
    return 0 < generation(tool) <= LAST_STARTING


def needs_older(game, tools):
    """The default tool is not of a generation known to start the library the game carries."""
    return bool(tools) and not may_start(tools[0]) and needs_generation_10(game)


def fitting(game, tools):
    """The installed tools that may start a stopping library, best first: the one the game was played with, then the
    measured families (UMU, Steam's own) before the others, the newest generation first, GameDeck's order last.
    A tool that failed for this game is left out."""
    learnt = memory(game)
    rows = [(0 if name_of(tool) == learnt['played'] else 1, 0 if family(tool) in MEASURED else 1, -generation(tool), index, tool)
            for index, tool in enumerate(tools or []) if may_start(tool) and name_of(tool) not in learnt['failed']]
    return [row[-1] for row in sorted(rows, key=lambda row: row[:4])]


def measured_fit(game, tools):
    """The same, kept to the families measured to start the library."""
    return [tool for tool in fitting(game, tools) if family(tool) in MEASURED]


def tool_for(game, tools):
    """The path of the tool to start the game with in place of the default, or '' to keep the default: the library's
    own rule first, then what the game's starts taught."""
    if not tools:
        return ''
    learnt = memory(game)
    default = tools[0]
    if needs_generation_10(game):
        fit = fitting(game, tools)
        if fit:
            return '' if fit[0] is default else str(fit[0].get('path') or '')
        return ''       # nothing that may start it is installed: no other Proton 11 is tried, the window says what to add
    if name_of(default) not in learnt['failed']:
        return ''
    reach = generation(default)
    rows = [(0 if name_of(tool) == learnt['played'] else 1, 0 if generation(tool) < reach else 1,
             -generation(tool) if generation(tool) < reach else generation(tool), index, tool)
            for index, tool in enumerate(tools) if index and generation(tool) > 0 and name_of(tool) not in learnt['failed']]
    return str(min(rows, key=lambda row: row[:4])[-1].get('path') or '') if rows else ''


def older_installed(game, tools):
    """For a runner that has its own default (UMU): the installed tool to give it when the game carries a library
    that needs one, else ''."""
    fit = fitting(game, tools) if needs_generation_10(game) else []
    return str(fit[0].get('path') or '') if fit else ''


def learn(game, tools, used, failed, duration):
    """The memory to keep after a start with the tool `used` (a path), or None when it teaches nothing. A session
    long enough to have been played remembers its tool and forgives it; a failed start notes it — unless the game
    was already played with it: a game that runs is not moved for one short session. A game without a fix has its
    tool noted at the second failed start in a row only (the first is kept as `once`)."""
    if not isinstance(game, dict) or game.get('runner') != 'proton':
        return None
    tool = next((tool for tool in tools or [] if str(tool.get('path') or '') == str(used or '')), None)
    name = name_of(tool)[:120]
    if not name or not generation(tool):
        return None
    before, once = memory(game), doubted(game)
    after, doubt = {'failed': list(before['failed']), 'played': before['played']}, once
    try:
        seconds = int(duration)
    except (TypeError, ValueError):
        return None
    if seconds >= PLAYED:
        after['played'], doubt = name, ''
        after['failed'] = [n for n in after['failed'] if n != name]
    elif failed is True and name not in after['failed'] and before['played'] != name:
        if once == name or carries_fix(game):
            after['failed'], doubt = (after['failed'] + [name])[-REMEMBERED:], ''
        else:
            doubt = name
    if after == before and doubt == once:
        return None
    return {**after, 'once': doubt} if doubt else after


def advice(game, tools, used=''):
    """What to tell the player after a failed start: which Proton to add, that the one they chose does not fit, or
    which one GameDeck takes next time; '' when there is nothing to say."""
    if not tools:
        return ''
    default = str(tools[0].get('path') or '')
    stops = library_stops(game)
    chosen = str((game or {}).get('compat_tool') or '') if isinstance(game, dict) else ''
    if chosen and default and os.path.realpath(chosen) != os.path.realpath(default):
        own = next((tool for tool in tools if os.path.realpath(str(tool.get('path') or '')) == os.path.realpath(chosen)), None)
        return tr(CHOSEN, CHOSEN_EN) if stops and not may_start(own) else ''
    following = tool_for(game, tools)
    if following and used and os.path.realpath(following) != os.path.realpath(str(used)):
        return tr(NEXT, NEXT_EN).format(name=next((name_of(tool) for tool in tools if str(tool.get('path') or '') == following), tr('un autre Proton', 'another Proton')))
    if following or not stops:
        return ''
    # Asked for only when none of the measured tools is installed: one that is there and failed is not asked again.
    return '' if any(may_start(tool) and family(tool) in MEASURED for tool in tools) else tr(ADVICE, ADVICE_EN)


def to_install(game, tools, used=''):
    """The AppID of the Steam tool to offer when the game stopped for want of a Proton 10 that is not installed, else 0."""
    return STEAM_TOOL if advice(game, tools, used) in (ADVICE, ADVICE_EN) else 0
