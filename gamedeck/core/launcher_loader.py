"""A repack that ships a Steam-emulator loader is started through it.

Measured on a console (Railbound · FitGirl by torrent): the installer finished, its 174 files were
verified, and the installation stopped on « choisis le lanceur » between `SmartSteamLoader.exe` and
`Windows/Railbound.exe`, both rated alike. Nobody can tell which one to take. The loader's own settings file names
the program it starts (`SmartSteamEmu.ini`, `Target = Windows\\Railbound.exe`): the loader is the launcher the
release was made with, and there is nothing to ask.

Same day, Metal Gear & Metal Gear 2 · DODI: three programs rated alike — `steamclient_loader.exe`, `launcher.exe`
and `METAL GEAR.exe`. `ColdClientLoader.ini` says `Exe=launcher.exe`; started through the loader the collection's
menu opens, and its Steam library is the original one, which only the loader satisfies. So the loader is chosen
whenever its settings name a program that is there, whatever else the folder holds.
"""
import re
import struct
from pathlib import Path

# Loader program → (settings file beside it, the key that names the program it starts).
LOADERS = {**dict.fromkeys(('smartsteamloader.exe', 'smartsteamloader_x64.exe'), ('smartsteamemu.ini', 'Target')),
           **dict.fromkeys(('steamclient_loader.exe', 'steamclient_loader_x32.exe', 'steamclient_loader_x64.exe'), ('coldclientloader.ini', 'Exe'))}


def _playable(row):
    return (isinstance(row, dict) and row.get('kind') == 'windows-executable' and row.get('installable') is not False
            and int(row.get('score') or 0) > 20 and isinstance(row.get('path'), str))


def _target(loader):
    """The program this loader starts, from the settings file beside it; None when it says nothing usable."""
    name, key = LOADERS[loader.name.casefold()]
    try:
        settings = next((p for p in loader.parent.iterdir() if p.name.casefold() == name and p.is_file() and not p.is_symlink()), None)
        text = settings.read_text(encoding='utf-8', errors='replace')[:200_000] if settings and settings.stat().st_size <= 1_000_000 else ''
    except OSError:
        return None
    found = re.search(r'(?im)^[ \t]*%s[ \t]*=[ \t]*"?([^"\r\n;#]{1,400}?)"?[ \t]*$' % key, text)
    if not found:
        return None
    relative = found.group(1).strip().replace('\\', '/')
    if not relative or relative.startswith('/') or ':' in relative or '..' in relative.split('/'):
        return None
    return loader.parent / relative


def _sixty_four(path):
    try:
        with open(path, 'rb') as fh:
            head = fh.read(4096)
        offset = struct.unpack_from('<I', head, 0x3c)[0]
        return head[offset:offset + 4] == b'PE\0\0' and struct.unpack_from('<H', head, offset + 4)[0] == 0x8664
    except (OSError, struct.error):
        return False


OWN_CLIENT = 'lsteamclient=d'
_RULE = re.compile(r'[A-Za-z0-9_.-]+=[A-Za-z0-9_,]+')


def own_steam_client(executable):
    """True when the program is a SmartSteamEmu loader whose settings name a Steam client library that is there.

    The game was started through its loader, and closed after
    thirty-five seconds — « SteamApi_Init returned false » in its own log, four tries. The loader brings the game its
    own ``steamclient64.dll``; under Proton the game also loads Proton's bridge to the real Steam client, which
    answers first and knows nothing of this game. With that bridge left out for this start, the game's log says
    « Steam Initialized » and its menu shows. A ColdClient loader starts fine as it is: it is not touched."""
    loader = Path(str(executable or ''))
    if loader.name.casefold() not in ('smartsteamloader.exe', 'smartsteamloader_x64.exe'):
        return False
    try:
        settings = next((p for p in loader.parent.iterdir() if p.name.casefold() == 'smartsteamemu.ini' and p.is_file() and not p.is_symlink()), None)
        text = settings.read_text(encoding='utf-8', errors='replace')[:200_000] if settings and settings.stat().st_size <= 1_000_000 else ''
    except OSError:
        return False
    for found in re.finditer(r'(?im)^[ \t]*SteamClientPath(?:64)?[ \t]*=[ \t]*"?([^"\r\n;#]{1,400}?)"?[ \t]*$', text):
        relative = found.group(1).strip().replace('\\', '/')
        if relative and not relative.startswith('/') and ':' not in relative and '..' not in relative.split('/') and (loader.parent / relative).is_file():
            return True
    return False


def client_rules(game):
    """The library rules a game is started with because of the client it brings: those saved for a community client
    , and Proton's own Steam bridge left out for a game that ships its Steam client library."""
    game = game if isinstance(game, dict) else {}
    rules = [r for r in game.get('community_dll_overrides') or [] if isinstance(r, str) and _RULE.fullmatch(r)]
    if OWN_CLIENT not in rules and str(game.get('runner') or '') in ('proton', 'umu', 'wine') and own_steam_client(game.get('executable')):
        rules.append(OWN_CLIENT)
    return rules


STAGED = 'client_rules_staged'


def launcher_behind(game):
    """True when the game's launcher was written before its start needed the rule for its own Steam client library:
    an installation older. Its launcher is rewritten after the next session (domains/crash_assist)."""
    game = game if isinstance(game, dict) else {}
    return OWN_CLIENT in client_rules(game) and OWN_CLIENT not in (game.get(STAGED) or [])


def mark_loader(analysis):
    """Make the loader the recommended, certain choice when its settings name a program that is there. Returns that row or None."""
    rows = analysis.get('candidates') if isinstance(analysis, dict) else None
    playable = [row for row in rows if _playable(row)] if isinstance(rows, list) else []
    loaders = [row for row in playable if Path(row['path']).name.casefold() in LOADERS]
    games = {str(Path(row['path'])).casefold(): row for row in playable if row not in loaders}
    fitting = [(row, target) for row in loaders if (target := _target(Path(row['path']))) is not None and str(target).casefold() in games]
    if not fitting or len({str(target).casefold() for _row, target in fitting}) != 1:
        return None  # No loader says how the release starts, or two say different things.
    wide = _sixty_four(fitting[0][1])
    chosen = next((row for row, _target_ in fitting if Path(row['path']).name.casefold().endswith('_x64.exe') == wide), fitting[0][0])
    chosen['recipe_match'] = True  # As certain as a recipe: the release itself says how it is started.
    rows.remove(chosen)
    rows.insert(0, chosen)
    analysis['recommended'] = chosen
    return chosen
