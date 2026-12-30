"""Which of a game's programs is the game: what the names of the files and the title of the game say together.

Two games installed from their Windows release:
- Torchlight II: ``TL2Diag/tl2diag.exe``, a diagnostic tool, was registered as the game without a question. A program
  named like the folder it sits in gets a bonus (« Game/Game.exe »): the tool had it, ``Torchlight2.exe`` had none.
- Starbound: ``starbound.exe`` (76) stood beside ``asset_packer.exe``, ``asset_unpacker.exe`` and
  ``mod_uploader.exe`` (70): too close to choose, so the player was asked. The game also ships its program twice, in
  ``win32/`` and in ``win64/``.

Three rules, applied to the candidates once they are all known:
- a program that carries the title of the game (« Torchlight II » and ``Torchlight2``: roman numerals are read as
  numbers) is the game;
- a diagnostic or development tool is not, wherever it sits;
- of two programs of the same name, one in a 32-bit folder and the other in a 64-bit folder, the second comes first;
- when one program only is left that nothing speaks against, among several, it is the game;
- a demo, a splash screen, a crack's copy or an Unreal development build is set back and never taken alone (launcher_doubt).
Nothing is removed from the list: the player who is asked still sees every program.
"""
import re
from pathlib import Path

from .catalog_common import normalize_title
from .dotnet_framework import is_photon_launcher

PROGRAMS = {'windows-executable', 'native-executable', 'portable'}
NAMED, TOOL, TWIN, ALONE, PLAIN = 30, 45, 14, 25, 60
TIED = 4                                  # Programs at the same best score before the top one is taken
BOOT, BOOTSTRAP = 50, 4 * 1024 * 1024   # An Unreal Engine bootstrap and its largest size
PHOTON_SIZE = 16 * 1024 * 1024           # The largest Photon Launcher read
GENERIC = {'launcher', 'launch', 'gamelauncher', 'start', 'starter'}   # Names that say nothing of the game
_TOOL = re.compile(r'(?:^|[._ -])(?:diag|diagnostics?|asset[._ -]?(?:un)?packer|(?:un)?packer|packager|mod[._ -]?uploader|uploader|'
                   r'dump(?:er)?|mapgen|converter|workshop|toolset)(?:[._ -]|$)|diag$|toolkit$|_ed$'   # mowas_2_ed, _workshop, nwtoolset
                   r'|^(?:vpk|hlmv|vbsp|vrad|vvis|vtex|bspzip|glview|hammer|dmxedit|mksheet|captioncompiler|makescenesimage|studiomdl|gmad|gmpublish|srcds\w*)$'   # Source SDK, srcds
                   r'|^(?:mdc|secmd|testgui|tablegenerator|worldmaster|glewinfo|coherentui_host|crashupload\w*)$|editor')   # Serious Sam II, PA, Battle Realms
_BITS_64 = {'win64', 'x64', 'bin64', '64', '64bit', 'x86_64', 'amd64', 'linux64', 'bin_x64', 'binaries_x64'}
_BITS_32 = {'win32', 'x86', 'bin32', '32', '32bit', 'i386', 'linux32', 'bin_x86'}


def is_tool(stem):
    return bool(_TOOL.search(str(stem or '').casefold()))


def _key(text):
    return normalize_title(text).replace(' ', '')


def named_after(title, stem):
    """The program's name is the title of the game, or the beginning of one in the other."""
    wanted, got = _key(title), _key(stem)
    if len(wanted) < 3 or len(got) < 3:
        return False
    # Or its initials — World of Padman ships `wop.x86_64`.
    initials = ''.join(word[0] for word in normalize_title(title).split() if word)
    return (got == wanted or (len(got) >= 4 and wanted.startswith(got)) or (len(wanted) >= 4 and got.startswith(wanted))
            or (len(initials) >= 3 and got == initials))


_MACHO = {b'\xfe\xed\xfa\xce', b'\xfe\xed\xfa\xcf', b'\xce\xfa\xed\xfe', b'\xcf\xfa\xed\xfe', b'\xca\xfe\xba\xbe'}


def is_macho(path):
    """A macOS program, whatever its name (`wop.x86_64.app/Contents/MacOS/wop.x86_64` in a unified release)."""
    try:
        with open(path, 'rb') as stream:
            return stream.read(4) in _MACHO
    except OSError:
        return False


def in_title(title, stem):
    """The program's name, without its digits, is a whole part of the title (six letters at least)."""
    got = re.sub(r'\d+$', '', _key(stem))
    return len(got) >= 6 and got in _key(title)


_ROMAN = {'ii': '2', 'iii': '3', 'iv': '4', 'v': '5', 'vi': '6'}


def from_title(title, stem):
    """The program's name is a run of the title's words (`sam2` from « Serious Sam II », roman numbers read as
    figures), or the title's initials when they are two letters or more and the name is exactly them (`pa`)."""
    words = [_ROMAN.get(w, w) for w in normalize_title(title).split() if w]
    got = _key(stem)
    if len(got) < 2 or len(words) < 2:
        return False
    if got == ''.join(w[0] for w in words if w and w[0].isalpha()):
        return True
    if any(w[0].isdigit() for w in words if w) and got == ''.join(w[0] for w in words if w):   # `h2` for « Hexen II »
        return True
    runs = {''.join(words[i:j]) for i in range(len(words)) for j in range(i + 2, len(words) + 1)}
    return len(got) >= 4 and got in runs


def _unwrapped(row, programs):
    """The program's path inside the package, without the one folder every program sits in (SteamRIP wraps all in one).
    The redistributables' folder beside it (`_CommonRedist/`) is not a second one."""
    from .torrent_launcher import BAD_LAUNCHER_DIRS
    parts = Path(str(row.get('relative') or '').strip('/')).parts
    kept = [Path(str(p.get('relative') or '').strip('/')).parts for p in programs]
    kept = [k for k in kept if k and not any(x.casefold() in BAD_LAUNCHER_DIRS for x in k[:-1])]
    firsts = {k[0] for k in kept}
    return Path(*parts[1:]) if len(firsts) == 1 and len(parts) > 1 and all(len(k) > 1 for k in kept) else Path(*parts) if parts else Path('.')


def _base(name):
    """`wopded.x86_64.exe` → `wopded`: the program's name without its platform suffixes."""
    stem = str(name or '').casefold()
    for suffix in ('.exe', '.x86_64', '.x86', '.bin', '.sh'):
        if stem.endswith(suffix):
            stem = stem[:-len(suffix)]
    return stem


def _bits(row):
    folders = {part.casefold() for part in Path(str(row.get('relative') or '')).parts[:-1]}
    return 64 if folders & _BITS_64 else 32 if folders & _BITS_32 else 0


def settle_launchers(rows, title=''):
    """Adjusts the scores of the programs among ``rows`` in place."""
    programs = [row for row in rows if row.get('kind') in PROGRAMS]
    twins, unspoken = {}, set()
    from .launcher_doubt import mark_doubts
    doubted = mark_doubts(rows, title)   # A demo, a splash screen, a crack's copy, an Unreal development build
    for row in programs:
        stem = Path(str(row.get('name') or '')).stem
        if id(row) in doubted:
            pass
        elif is_tool(stem):
            row['score'] -= TOOL
        else:
            if row['score'] >= PLAIN:                # as the analysis left it: no helper, server or installer name
                unspoken.add(id(row))
            if title and named_after(title, stem):
                row['score'] += NAMED
            elif title and in_title(title, stem):   # `splintercell3` in « Tom Clancy's Splinter Cell Chaos Theory »
                row['score'] += NAMED
            elif title and from_title(title, stem):   # `Sam2` in « Serious Sam II », `PA` for Planetary Annihilation
                row['score'] += NAMED
        twins.setdefault(str(row.get('name') or '').casefold(), []).append(row)
    lesser, boosted = set(), set()
    # `wopded` beside `wop` (q3ded beside quake3): a game's dedicated server, never the game.
    bases = {_base(row.get('name')) for row in programs}
    for row in programs:
        base = _base(row.get('name'))
        if len(base) > 3 and base.endswith('ded') and base[:-3] in bases:
            row['score'] -= TOOL
            unspoken.discard(id(row))
    for same in twins.values():
        if len(same) > 1 and any(_bits(row) == 64 for row in same):
            for row in same:
                # The same name at the top, beside its 64-bit build, is the launcher
                if _bits(row) == 32 or (_bits(row) == 0 and '/' not in str(row.get('relative') or '').strip('/')):
                    row['score'] -= TWIN
                    lesser.add(id(row))
    # The Forest: `TheForest.exe` and `TheForest32.exe`, 131 each in the same folder,
    # asked the player to choose. A program named like another of its folder plus « 32 » or « x86 » is its 32-bit build.
    places = {(str(Path(str(row.get('relative') or '')).parent).casefold(), _base(row.get('name'))): row for row in programs}
    for (place, base), row in places.items():
        for tail in ('_x86', '-x86', 'x86', '_32', '-32', '32'):
            if len(base) > len(tail) + 1 and base.endswith(tail) and (place, base[:-len(tail)]) in places and id(row) not in lesser:
                row['score'] -= TWIN
                lesser.add(id(row))
                break
    # Satisfactory (SteamRIP): `Engine/Binaries/Win64/FactoryGameSteam-Win64-Shipping.exe`
    # (103) was registered instead of the root `FactoryGameSteam.exe` (70), and stopped before its menu: started alone, an
    # Unreal Engine program does not find its project (« ../../../FactoryGameSteam/FactoryGameSteam.uproject »). The small
    # program named like it, higher in the tree, is the engine's bootstrap that Steam starts: it passes the project.
    for row in programs:
        base = _base(row.get('name'))
        for tail in ('-win64-shipping', '-win32-shipping'):
            if not base.endswith(tail) or len(base) <= len(tail):
                continue
            depth = len(Path(str(row.get('relative') or '')).parts)
            for boot in programs:
                if (_base(boot.get('name')) == base[:-len(tail)] and len(Path(str(boot.get('relative') or '')).parts) < depth
                        and 0 < int(boot.get('size') or 0) <= BOOTSTRAP):
                    boot['score'] += BOOT
                    if id(row) not in lesser:
                        row['score'] -= TWIN
                        lesser.add(id(row))
    # Funnel Runners (SteamRIP): `FunnelRunners.exe` at the top of the package and
    # `StormEscape/Binaries/Win64/StormEscape-Win64-Shipping.exe`: the Unreal project is not named like the game, so the
    # rule above does not pair them. When the package is an Unreal one (`Engine/` beside the project's folder, or the
    # project's `Content/Paks/`), the only small program at its top is the bootstrap, whatever its name — and whatever
    # the project's folder is called (Eggstraction: `Eggstraction/Binaries/Win64/ChickenGame-Win64-Shipping.exe`).
    for row in programs:
        match = re.fullmatch(r'(.+)-win(?:64|32)-shipping', _base(row.get('name')))
        rel = _unwrapped(row, programs).parts
        if (not match or id(row) in lesser or len(rel) != 4 or rel[0].casefold() == 'engine'
                or rel[1].casefold() != 'binaries' or not row.get('path')):
            continue
        top = Path(str(row['path'])).parents[3]
        if not ((top / 'Engine').is_dir() or (top / rel[0] / 'Content' / 'Paks').is_dir()):
            continue
        tops = [boot for boot in programs if boot is not row and len(_unwrapped(boot, programs).parts) == 1
                and 0 < int(boot.get('size') or 0) <= BOOTSTRAP and id(boot) not in doubted
                and not is_tool(_base(boot.get('name'))) and _base(boot.get('name')) not in GENERIC]
        if len(tops) == 1:
            tops[0]['score'] += BOOT
            row['score'] -= TWIN
            lesser.add(id(row))
    # Phasmophobia (SteamRIP): the game started alone only says « Launch game using
    # Photon Launcher ». The release's `Launcher.exe` (a .NET program named PhotonLauncher) is how it is started; it is
    # chosen, and its .NET Framework 4.8 is put in the prefix at the first launch (dotnet_framework, winetricks_run).
    for row in programs:
        # The FriendShip (Online-Fix): the game alone says « Launch game from EOSAuthLauncher.exe ».
        if ((_base(row.get('name')) == 'eosauthlauncher') or ('launcher' in _base(row.get('name')) and row.get('path')
                and 0 < int(row.get('size') or 0) <= PHOTON_SIZE and is_photon_launcher(row['path']))):
            place = Path(str(row.get('relative') or '')).parent
            row['score'] += BOOT
            boosted.add(id(row))
            for other in programs:
                if other is not row and Path(str(other.get('relative') or '')).parent == place and id(other) not in lesser:
                    other['score'] -= TWIN
                    lesser.add(id(other))
    # The Riftbreaker (Online-Fix): `bin/Launcher.exe` and `bin/riftbreaker_win_release.exe`,
    # 70 each, and the launcher was recommended. A program named only « launcher » (and not one the game needs, above)
    # beside a program whose name holds a word of the title is set back: the other one is the game.
    words = {w for w in normalize_title(title).split() if len(w) >= 5}
    for row in programs:
        if _base(row.get('name')) not in GENERIC or id(row) in boosted or id(row) in lesser:
            continue
        place = Path(str(row.get('relative') or '')).parent
        if any(other is not row and Path(str(other.get('relative') or '')).parent == place and not is_tool(_base(other.get('name')))
               and any(w in _base(other.get('name')) for w in words) for other in programs):
            row['score'] -= TWIN
            lesser.add(id(row))
    # Counter-Strike: Source: `cstrike`, `cstrike_win64`, `win32_cstrike`,
    # `win64_cstrike` side by side, all at 70: one program in four builds. The `_win64` one is kept (as Steam starts it and
    # SplitDeck's handler names it), then `win64_`, then the plain name; the others are set back.
    builds = {}
    for row in programs:
        base = _base(row.get('name'))
        core = re.sub(r'^win(?:32|64)_|_win(?:32|64)$', '', base)
        if core != base or any(_base(o.get('name')) in (f'{core}_win64', f'win64_{core}', f'{core}_win32', f'win32_{core}') for o in programs):
            place = str(Path(str(row.get('relative') or '')).parent).casefold()
            rank = 0 if base.endswith('_win64') else 1 if base.startswith('win64_') else 2 if base == core else 3
            builds.setdefault((place, core), []).append((rank, row))
    for same in builds.values():
        if len(same) > 1:
            same.sort(key=lambda pair: pair[0])
            for _rank, row in same[1:]:
                if id(row) not in lesser:
                    row['score'] -= TWIN
                    lesser.add(id(row))
    # Heroes of Hammerwatch: `HWR.exe`, `PACKAGER.exe` and `HWRToolkit.exe`, 70 each. The
    # title does not name the program (« HWR »); once the two tools are set back, one program is left that nothing
    # speaks against: it is the game.
    plain = [row for row in programs if id(row) in unspoken and id(row) not in lesser]
    if len(plain) == 1 and len(programs) > 1:
        plain[0]['score'] += ALONE
    # Garry's Mod, Counter-Strike: Source, Civilization V: dozens of programs
    # at the same score (Garry's Mod: 36 at 70, the Source SDK's tools among them) and the player asked to choose. When
    # four or more share the best score and exactly one of them sits at the top of the package, that one is the game.
    if not boosted:
        best = max((row['score'] for row in programs if not is_tool(_base(row.get('name'))) and id(row) not in doubted), default=None)
        tied = [row for row in programs if best is not None and row['score'] == best and not is_tool(_base(row.get('name'))) and id(row) not in doubted]
        top = [row for row in tied if len(_unwrapped(row, programs).parts) == 1]   # SteamRIP's one wrapping folder
        if len(tied) >= TIED and len(top) == 1:
            top[0]['score'] += ALONE
    return rows
