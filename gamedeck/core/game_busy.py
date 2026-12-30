"""Why a game's files cannot be touched right now, said for the case it is.

Removing a game imported from a local folder was refused with « Quitte
le jeu avant de le désinstaller » while another game was running. GameDeck does not know the Steam identifier of such a
game, so it cannot tell that the running one is another: the refusal stands, but it now says that, and which Steam
applications are running.

Human Fall Flat, installed by GameDeck, was refused while Barotrauma ran in a SplitDeck
session, though nothing used its folder. For a game without a Steam identifier, the processes are now asked: when none
works in the game's folder (current folder, program, or a path given to it — Proton's ``Z:\\`` form included), the
files are free. When the processes cannot be read, the refusal stands.
"""
import os
from pathlib import Path

from .i18n import is_french, tr

# What the callers name, in English: « Quitte le jeu avant de le désinstaller » → "Quit the game before uninstalling it".
_ACTIONS_EN = {'de le désinstaller': 'uninstalling it', 'de changer sa langue': 'changing its language',
               'd’appliquer une mise à jour': 'applying an update', 'de restaurer une mise à jour': 'restoring an update',
               'de corriger l’état de mise à jour': 'fixing its update state', 'de déplacer ses fichiers': 'moving its files',
               'de changer son Proton': 'changing its Proton', 'de le réparer': 'repairing it'}


def _quit(action):
    return tr(f'Quitter le jeu avant {action}', f'Quit the game before {_ACTIONS_EN.get(action, action)}')


def busy_answer(app, game, action):
    """``{'ok': False, …}`` when the game's files may be in use, None otherwise. ``action``: « de le désinstaller »."""
    lock = getattr(app, '_controller_lock', None)
    if lock is None:                                  # a host without the list of running applications: its own rule, the plain sentence
        return {'ok': False, 'error': _quit(action), 'game_running': True} if app._game_files_busy(game) else None
    with lock:
        active = sorted(app._active_apps)
    if not active:
        return None
    try:
        aid = int((game or {}).get('steam_appid') or 0)
    except (TypeError, ValueError):
        aid = 0
    if aid and aid not in active:
        return None
    if aid and not shared(app, aid):
        return {'ok': False, 'error': _quit(action), 'game_running': True, 'running_app_ids': active}
    # No identifier, or one several installed games carry (Lethal Company refused while Murky Divers ran,
    # releases that both start under 480): the identifier says nothing of this game; its folder does.
    if folder_in_use((game or {}).get('install_dir')) is False:
        return None
    if not is_french():
        why = 'its Steam identifier is also the one of another installed game' if aid else 'this game has no known Steam identifier'
        return {'ok': False, 'game_running': True, 'unidentified': True, 'running_app_ids': active,
                'error': f'A game is running, and GameDeck cannot tell whether it is this one ({why}): quit the running game before {_ACTIONS_EN.get(action, action)}'}
    why = 'son identifiant Steam est aussi celui d’un autre jeu installé' if aid else 'ce jeu n’a pas d’identifiant Steam connu'
    return {'ok': False, 'game_running': True, 'unidentified': True, 'running_app_ids': active,
            'error': f'Un jeu est en cours, et GameDeck ne sait pas si c’est celui-ci ({why}) : quitter le jeu en cours avant {action}'}


def shared(app, aid):
    """True when more than one game of the library carries the Steam identifier ``aid``."""
    library = getattr(app, 'library', None)
    try:
        rows = library.list() if library is not None else []
    except Exception:
        return False
    count = 0
    for row in rows or []:
        try:
            count += int((row or {}).get('steam_appid') or 0) == aid
        except (TypeError, ValueError):
            continue
    return count > 1


def folder_in_use(folder, proc='/proc'):
    """True when a process works in ``folder``, False when none does, None when it cannot be told."""
    try:
        root = Path(str(folder or '')).resolve(strict=True)
    except (OSError, RuntimeError):
        return None
    if not str(folder or '').strip() or not root.is_dir() or root == Path(root.anchor):
        return None
    unix = str(root)
    wine = ('z:' + unix.replace('/', '\\')).lower()
    me, read = os.getpid(), 0
    try:
        entries = [entry for entry in os.scandir(proc) if entry.name.isdigit() and int(entry.name) != me]
    except OSError:
        return None
    for entry in entries:
        for link in ('cwd', 'exe'):
            try:
                target = os.readlink(os.path.join(entry.path, link))
            except OSError:
                continue
            read += 1
            if target == unix or target.startswith(unix + '/'):
                return True
        try:
            with open(os.path.join(entry.path, 'cmdline'), 'rb') as handle:
                words = handle.read(65536).split(b'\0')
        except OSError:
            continue
        for word in words:
            text = word.decode('utf-8', 'replace')
            low = text.lower()
            if text == unix or text.startswith(unix + '/') or low == wine or low.startswith(wine + '\\'):
                return True
    return False if read else None
