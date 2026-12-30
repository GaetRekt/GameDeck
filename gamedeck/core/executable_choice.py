"""Which file may become the program of an installed game.

Torchlight II had been registered with its diagnostic tool, and
`set_game_executable` refused the game's real program — « Executable not in candidate list » — because an
installation that chose by itself keeps no list. The only way out was to import the game a second time.

A program may be chosen when the installation listed it, or when it is a real program inside the game's own folder.
An uninstaller or a redistributable is never one: started as the game, it would remove or reinstall something.
"""
from pathlib import Path

from .safety import is_elf, is_within
from .i18n import tr

WINDOWS = ('wine', 'proton', 'umu')
OUTSIDE = 'Ce fichier n’est pas un programme du dossier de ce jeu.'
HELPER = 'Ce programme est un installateur, un désinstallateur ou un composant, pas le jeu.'
CLIENT = 'Ce jeu se lance par un client ou propose plusieurs modes : son programme ne se choisit pas ici.'
ADOPTED = 'Ce jeu est un raccourci Steam adopté : Steam lance la cible du raccourci, pas un programme choisi ici.'
NO_FOLDER = 'Le dossier de ce jeu est introuvable.'
SHOWN, WALKED = 40, 200_000


def _program(path, runner):
    from .inno_installer import is_windows_pe
    from .torrent_launcher import scriptish
    return is_windows_pe(path) if runner in WINDOWS else (is_elf(path) or scriptish(path))


def _fixed(game):
    """The games whose program is not GameDeck's to choose."""
    if game.get('launch_modes') is not None or game.get('community_pair_id'):
        return {'ok': False, 'code': 'started-by-a-client', 'error': tr(CLIENT, 'This game starts through a client or offers several modes: its program is not chosen here.')}
    if game.get('adopted_shortcut') or game.get('launch_backend') == 'steam-shortcut':
        return {'ok': False, 'code': 'started-by-steam', 'error': tr(ADOPTED, 'This game is an adopted Steam shortcut: Steam launches the shortcut’s target, not a program chosen here.')}     # 007 First Light listed the files of its own Wine
    return None


def refusal(game, executable):
    """None when ``executable`` may become the program of ``game``, else the answer to give."""
    if executable in (game.get('executable_candidates') or []):
        return None
    root = str(game.get('install_dir') or '')
    if not root or not isinstance(executable, str) or not executable.startswith('/'):
        return {'ok': False, 'error': 'Executable not in candidate list'}
    fixed = _fixed(game)
    if fixed:
        return fixed
    path = Path(executable)
    try:
        inside = is_within(path, Path(root)) and path != Path(root) and path.is_file() and not path.is_symlink()
        program = inside and _program(path, str(game.get('runner') or 'native'))
    except OSError:
        inside = program = False
    if not program:
        return {'ok': False, 'code': 'not-a-program-of-this-game', 'error': tr(OUTSIDE, 'This file is not a program of this game’s folder.')}
    from .torrent_analyzer import PayloadAnalyzerBase
    relative = path.relative_to(root) if not Path(root).is_symlink() else Path(path.name)
    if PayloadAnalyzerBase.suspicious_launcher(relative):
        return {'ok': False, 'code': 'not-a-game-program', 'error': tr(HELPER, 'This program is an installer, an uninstaller or a component, not the game.')}
    return None


def programs(game):
    """The programs of the game's own folder that may be chosen, the most likely first, the current one marked."""
    from .torrent_analyzer import PayloadAnalyzerBase
    root = Path(str(game.get('install_dir') or ''))
    if not str(game.get('install_dir') or '') or not root.is_dir():
        return {'ok': False, 'code': 'no-folder', 'error': tr(NO_FOLDER, 'The folder of this game cannot be found.'), 'items': []}
    fixed = _fixed(game)
    if fixed:
        return {**fixed, 'items': []}
    windows = str(game.get('runner') or 'native') in WINDOWS
    only = (lambda p: p.suffix.lower() == '.exe') if windows else None
    found = PayloadAnalyzerBase(max_files=WALKED).analyze(root, {}, extra_filter=only, title=game.get('title'))
    current, rows = str(game.get('executable') or ''), []
    for row in found.get('candidates') or []:
        if refusal({**game, 'executable_candidates': []}, str(row.get('path') or '')) is None:
            rows.append({'path': row['path'], 'relative': row['relative'], 'current': row['path'] == current})
    rows.sort(key=lambda row: not row['current'])       # stable: the current one first, the rest in the order of likelihood
    return {'ok': True, 'items': rows[:SHOWN], 'more': max(0, len(rows) - SHOWN), 'current': current}
