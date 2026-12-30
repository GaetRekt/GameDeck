"""Local Plutonium recipe. Remote metadata never supplies paths, commands or a launch plan.

Facts taken from the official client behaviour as automated by DeckOps (MIT): the client
lives in ``AppData/Local/Plutonium`` of its Wine prefix, reads the game folders from
``config.json`` (``t4Path``, ``t5Path``, ``t6Path``, ``iw5Path``) and starts a mode with
``bin/plutonium-launcher-win32.exe plutonium://play/<mode>``.
"""
import json
import os
from pathlib import Path, PurePosixPath

from .atomic_io import atomic_read_text, atomic_write_text
from .community_profiles import regular_inside
from .inno_installer import is_windows_pe
from .i18n import tr

BOOTSTRAPPER = {'url': 'https://cdn.plutonium.pw/updater/plutonium.exe', 'name': 'plutonium.exe',
                'size': 4863736, 'sha256': '85d1d1ca4d5881d9b98928c2006fb0eec9655e2705fe74088e6f974a19703f0f'}
LAUNCHER = 'bin/plutonium-launcher-win32.exe'
CLIENT_SUBDIR = PurePosixPath('pfx/drive_c/users/steamuser/AppData/Local/Plutonium')

# code -> Steam store ids of the base game, config key, (mode id, label, protocol key, executable)
GAMES = {
    't4': {'name': 'Call of Duty: World at War', 'appids': (10090,), 'path_key': 't4Path',
           'modes': (('solo', 'Solo / Zombies', 't4sp', 'CoDWaW.exe'), ('multiplayer', 'Multijoueur', 't4mp', 'CoDWaWmp.exe'))},
    't5': {'name': 'Call of Duty: Black Ops', 'appids': (42700, 42710), 'path_key': 't5Path',
           'modes': (('solo', 'Solo / Zombies', 't5sp', 'BlackOps.exe'), ('multiplayer', 'Multijoueur', 't5mp', 'BlackOpsMP.exe'))},
    't6': {'name': 'Call of Duty: Black Ops II', 'appids': (202970, 202990, 212910), 'path_key': 't6Path',
           'modes': (('multiplayer', 'Multijoueur', 't6mp', 't6mp.exe'), ('zombies', 'Zombies', 't6zm', 't6zm.exe'))},
    'iw5': {'name': 'Call of Duty: Modern Warfare 3', 'appids': (42680, 42690, 115300), 'path_key': 'iw5Path',
            'modes': (('multiplayer', 'Multijoueur', 'iw5mp', 'iw5mp.exe'),)},
}
# The client runs its own executables (games/t4mp.exe, games/t5mp.exe): these modes need the game's multiplayer data, which a
# repack may keep while dropping the game's own multiplayer executable.
MODE_DATA = {'t4mp': 'common_mp.ff', 't5mp': 'common_mp.ff'}
STORE_APPIDS = tuple(appid for game in GAMES.values() for appid in game['appids'])


def game_code(entry):
    """Plutonium game of a catalogue entry, from its exact Steam store identity only."""
    appid = entry.get('store_appid') if isinstance(entry, dict) else None
    if type(appid) is not int or entry.get('identity_unreliable'):
        return ''
    return next((code for code, game in GAMES.items() if appid in game['appids']), '')


def _present(root, name):
    """One regular Windows executable with this name, whatever its letter case."""
    try:
        matches = [p for p in root.iterdir() if p.name.casefold() == name.casefold()]
    except OSError:
        return False
    return len(matches) == 1 and regular_inside(root, matches[0].name) and is_windows_pe(matches[0])


# World at War SteamRIP « 1.7 »: both Plutonium clients
# refused to load, `zone/english/patch.ff` was not in the release. The base data the client loads first is looked for.
BASE_DATA = {'t4': 'patch.ff'}


def _data(root, key, wanted=None):
    """The multiplayer data file of this mode, as a regular file in a folder of `zone`."""
    wanted = wanted or MODE_DATA.get(key)
    try:
        zones = [p for p in root.iterdir() if p.name.casefold() == 'zone' and not p.is_symlink() and p.is_dir()] if wanted else []
        folders = [p for p in zones[0].iterdir() if not p.is_symlink() and p.is_dir()][:64] if len(zones) == 1 else []
        return any(not f.is_symlink() and f.is_file() for folder in folders for f in folder.iterdir() if f.name.casefold() == wanted)
    except OSError:
        return False


def _game_folders(root, executable):
    """The installation folder, then the folder of the game's registered executable when the archive kept the game one
    level down (a pre-installed release unpacks as « <release>/Call of Duty World At War/… »)."""
    folders = [root]
    inner = Path(str(executable or '')).parent
    try:
        inside = executable and inner != root and root in inner.parents and os.path.realpath(inner) == os.path.join(os.path.realpath(root), *inner.relative_to(root).parts)
    except (OSError, ValueError):
        inside = False
    if inside and inner.is_dir() and not any(ch in str(inner) for ch in '"\r\n\\') and len(str(inner)) <= 1024:
        folders.append(inner)
    return folders


def base_plan(game, entry):
    code = game_code(entry)
    if not code:
        raise ValueError(tr('Ce jeu n’est pas un jeu de base Plutonium identifié', 'This game is not an identified Plutonium base game'))
    root = Path(str(game.get('install_dir') or ''))
    if not game.get('install_dir') or not root.is_absolute() or root.is_symlink() or not root.is_dir():
        raise ValueError(tr('Dossier du jeu introuvable', 'Game folder not found'))
    if any(ch in str(root) for ch in '"\r\n\\') or len(str(root)) > 1024:
        raise ValueError(tr('Chemin du jeu incompatible avec la configuration Plutonium', 'Game path incompatible with the Plutonium setup'))
    if game.get('runner') not in {'wine', 'proton', 'umu'}:
        raise ValueError(tr('Un runtime Windows compatible est requis', 'A compatible Windows runtime is required'))
    spec = GAMES[code]
    for base in _game_folders(root, game.get('executable')):
        modes = [{'id': mode, 'label': label, 'key': key} for mode, label, key, exe in spec['modes'] if _present(base, exe) or _data(base, key)]
        if modes and BASE_DATA.get(code) and not _data(base, '', BASE_DATA[code]):
            raise ValueError(tr(f'Installation incomplète pour Plutonium : zone/<langue>/{BASE_DATA[code]} absent. Choisir une autre édition du jeu.', f'Incomplete installation for Plutonium: zone/<language>/{BASE_DATA[code]} missing. Choose another edition of the game.'))
        if modes:
            return {'code': code, 'name': spec['name'], 'path_key': spec['path_key'], 'install_root': str(base), 'modes': modes}
    raise ValueError(tr('Exécutables du jeu attendus par Plutonium absents ou invalides', 'Game executables expected by Plutonium missing or invalid'))


def wine_path(linux_path):
    """Z: drive notation, as read by the client inside its prefix."""
    return 'Z:' + str(linux_path).replace('/', '\\')


def client_dir(prefix):
    return Path(prefix).joinpath(*CLIENT_SUBDIR.parts)


def client_ready(prefix):
    """The official updater has downloaded the client (it does so before the login screen)."""
    root = client_dir(prefix)
    return regular_inside(root, LAUNCHER) and is_windows_pe(root / LAUNCHER)


def write_game_path(prefix, selected):
    """Set this game's folder in config.json; every other key (session, settings) is preserved."""
    path = client_dir(prefix) / 'config.json'
    try:
        data = json.loads(atomic_read_text(path, max_bytes=1024 * 1024))
    except FileNotFoundError:
        data = {}
    except (ValueError, RecursionError):
        raise ValueError(tr('Configuration Plutonium illisible ; fichier préservé', 'Unreadable Plutonium configuration; file preserved')) from None
    if not isinstance(data, dict):
        raise ValueError(tr('Configuration Plutonium invalide ; fichier préservé', 'Invalid Plutonium configuration; file preserved'))
    value = wine_path(selected['install_root'])
    if data.get(selected['path_key']) == value:
        return False
    data[selected['path_key']] = value
    atomic_write_text(path, json.dumps(data, indent=2, ensure_ascii=False))
    return True


def launch_targets(selected, ready):
    """Modes offered by the private shortcut. Before the client exists, only its own updater/login."""
    connect = {'id': 'connect', 'label': 'Connexion et mise à jour Plutonium', 'executable': BOOTSTRAPPER['name'], 'arguments': []}
    if not ready:
        return [connect]
    return [*({'id': mode['id'], 'label': mode['label'], 'executable': LAUNCHER, 'arguments': ['plutonium://play/' + mode['key']]}
              for mode in selected['modes']), connect]
