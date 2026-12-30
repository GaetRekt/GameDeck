"""Black Ops 4 through CB Launcher takes the player's name chosen in GameDeck (see core.player_profiles).

Measured on a console: the Project BO4 client shows « steamuser » in the menus and to the other
players of an online lobby. Its name is `identity.name` in `project-bo4.json`, beside the game's program (the client's
FAQ: « use the launcher and select Change Username or manually edit project-bo4.json »). Before the game starts, as
for the other Call of Duty, that name is set: always when it was chosen in GameDeck's settings, and only in place of
the name every player gets when it was not. Every other key of the file is kept (its `xuid` among them); a file that
does not read as that client's, a link, or one bigger than such a file is left alone.

The game's folder is reached through the short link GameDeck owns for the association (core.community_cb_short_root),
which only Black Ops 4 has."""
import json
import os
import stat
from pathlib import Path

FILE, LIMIT = 'project-bo4.json', 64 * 1024
EVERYONE = ('', 'steamuser', 'unknown soldier', 'player')     # names the client or the release gives every player


def _game_folder(game, home):
    # The launch plan keeps only the association's id (`community-…`); the short link exists for Black Ops 4 only.
    pair = str(game.get('community_pair_id') or game.get('id') or '') if isinstance(game, dict) else ''
    if not (pair.startswith('community-') and home):
        return None
    from .community_cb_short_root import alias
    link = alias(Path(str(home)) / '.local/share/gamedeck/tools', pair)
    try:
        target = os.readlink(link)
    except OSError:
        return None
    folder = Path(target)
    return folder if folder.is_absolute() and not folder.is_symlink() and folder.is_dir() else None


def ensure(game, name, explicit, home=None):
    """`[path]` when the name was written, `[]` otherwise. Never raises."""
    try:
        folder = _game_folder(game, home)
        if folder is None or not name:
            return []
        path = folder / FILE
        info = os.lstat(path)
        if not stat.S_ISREG(info.st_mode) or info.st_size > LIMIT or info.st_uid != os.geteuid():
            return []
        data = json.loads(path.read_bytes())
        identity = data.get('identity') if isinstance(data, dict) else None
        if not isinstance(identity, dict) or not isinstance(identity.get('name', ''), str):
            return []
        current = identity.get('name', '')
        if current == name or (not explicit and current.strip().casefold() not in EVERYONE):
            return []
        identity['name'] = name
        from .user_io import safe_atomic_write
        safe_atomic_write(path, json.dumps(data, indent=4).encode('utf-8'), stat.S_IMODE(info.st_mode))
        return [str(path)]
    except Exception:
        return []
