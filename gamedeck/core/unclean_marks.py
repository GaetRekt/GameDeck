"""The question « run the game in safe mode ? » is not asked after a game was closed from Steam.

Seen on a console: Call of Duty 2, Call of Duty 4 and World at War leave a four-byte file
while they run and remove it when they are quit from their own menu. Closed from Steam's menu — the way a game is
left with a controller — the file stays, and the next launch opens a Windows box: « It appears that … did not quit
properly the last time it ran. Do you want to run the game in safe mode ? » with « Yes » under the focus. It waits
for a keyboard, and « Yes » puts the game's video settings back to their defaults.

The file is `__<program>` beside the program (`__iw3sp`, `__CoD2SP_s`), and for World at War in its Windows profile
(`AppData/Local/Activision/CoDWaW/__CoDWaW`). Before one of these games starts, GameDeck removes it: an ordinary
file of that exact name, sixteen bytes at most, inside the game's own folder or its own prefix — never a link, never
anything else. Their multiplayer programs follow the same naming and are taken with them.
"""
import os
import stat
from pathlib import Path

PROGRAMS = ('iw3sp', 'iw3mp', 'CoD2SP_s', 'CoD2MP_s', 'CoDWaW', 'CoDWaWmp')
PROFILE = 'AppData/Local/Activision/CoDWaW'      # where World at War keeps its own, under each Windows user of the prefix
MAX_BYTES, MAX_ENTRIES, MAX_USERS = 16, 4096, 8
_NAMES = {('__' + name).casefold() for name in PROGRAMS}


def concerns(game):
    """The game starts one of the programs that leave such a file."""
    exe = game.get('executable') if isinstance(game, dict) else None
    return isinstance(exe, str) and Path(exe).stem.casefold() in {name.casefold() for name in PROGRAMS}


def _inside(folder, root):
    try:
        return os.path.commonpath([os.path.realpath(folder), os.path.realpath(root)]) == os.path.realpath(root)
    except (OSError, ValueError):
        return False


def _folders(game):
    exe, install, prefix = (str(game.get(key) or '') for key in ('executable', 'install_dir', 'prefix'))
    out = []
    beside = Path(exe).parent
    if exe.startswith('/') and (not install or _inside(beside, install)):
        out.append(beside)
    users = Path(prefix) / 'pfx/drive_c/users' if prefix.startswith('/') else None
    if users is not None:
        try:
            with os.scandir(users) as entries:
                for index, entry in enumerate(entries):
                    if index >= MAX_USERS * 4 or len(out) > MAX_USERS:
                        break
                    if entry.is_dir(follow_symlinks=False) and _inside(Path(entry.path) / PROFILE, prefix):
                        out.append(Path(entry.path) / PROFILE)
        except OSError:
            pass
    return out


def clear(game):
    """Removes the marks of an unfinished session of this game. Returns the names removed; never raises."""
    removed = []
    try:
        if not concerns(game):
            return removed
        for folder in _folders(game):
            try:
                with os.scandir(folder) as entries:
                    names = [entry.name for index, entry in enumerate(entries) if index < MAX_ENTRIES and entry.name.casefold() in _NAMES]
            except OSError:
                continue
            for name in names:
                path = folder / name
                try:
                    info = os.lstat(path)
                    if stat.S_ISREG(info.st_mode) and info.st_size <= MAX_BYTES:
                        os.unlink(path)
                        removed.append(name)
                except OSError:
                    continue
    except Exception:
        return removed
    return removed


def clear_for(app, game_id):
    """The same from the backend, for a game or for the game of a launcher association (`community-…`)."""
    try:
        game = app.library.get(game_id) if isinstance(game_id, str) else None
        if not isinstance(game, dict) and isinstance(game_id, str) and game_id.startswith('community-') and getattr(app, '_community_mutation_lock', None) is not None:
            from .community_access import service_for
            saved = service_for(app).cb._state().get(game_id)
            game = app.library.get(saved.get('game_id')) if isinstance(saved, dict) and isinstance(saved.get('game_id'), str) else None
        return clear(game) if isinstance(game, dict) else []
    except Exception:
        return []


def before_mode(app, game_id):
    """What is done once a mode was chosen, before the game is started: what an earlier version wrote in CB Launcher's settings is
    taken back (community_cb_window), the player's name is applied (player_names), and the mark of an unfinished
    session is removed. Never raises."""
    try:
        from .community_cb_window import before_launch
        before_launch(app, game_id)
    except Exception:
        pass
    try:                                        # The player's name, and a profile when the game would ask for one
        from ..domains.player_names import before_mode as name_before_mode
        name_before_mode(app, game_id)
    except Exception:
        pass
    return clear_for(app, game_id)
