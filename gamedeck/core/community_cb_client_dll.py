"""The client CB brings for Black Ops 4 must be the one the game loads.

CB's Project BO4 client is `XInput9_1_0.dll` beside the game. Wine keeps its own builtin of that DLL unless told
otherwise, so under Proton the game started without CB's client. Releases may also carry an older Project BO4 client
as `d3d11.dll` (the SteamRIP one is), which Wine does load from the game's folder.
- The old client alone reaches the menus, but every match answers « Failed to host lobby », offline as online.
- With both clients loaded, the game stops on « Import 'GetSystemMetrics' not found! ».
- With CB's client alone, the master server is « ONLINE », the in-game lobby browser lists the open lobbies, and a
  Zombies match starts (Blood of the Dead, round 1).

So GameDeck asks Wine for the native XInput9_1_0 in that game's launches. At configuration it renames an old Project
BO4 `d3d11.dll` to `d3d11.dll.gamedeck-old-client`: nothing is deleted, and renaming it back restores the release."""
import os
import stat
from .i18n import tr

RULES = {'bo4': ('xinput9_1_0=n,b',)}
OLD, KEPT, MARK, LIMIT = 'd3d11.dll', 'd3d11.dll.gamedeck-old-client', b'Project-BO4', 64 * 1024 * 1024


def rules(code):
    return list(RULES.get(code, ()))


def retire_old_client(selected):
    """User side, at configuration: the old client is set aside, never a graphics DLL that is not Project BO4's."""
    if not isinstance(selected, dict) or selected.get('code') not in RULES:
        return False
    root = selected.get('install_root')
    if not isinstance(root, str) or not os.path.isabs(root):
        raise ValueError(tr('Dossier du jeu invalide', 'Invalid game folder'))
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        try:
            info = os.stat(OLD, dir_fd=fd, follow_symlinks=False)
        except FileNotFoundError:
            return False
        if not stat.S_ISREG(info.st_mode) or info.st_size > LIMIT:
            return False
        handle = os.open(OLD, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd)
        with os.fdopen(handle, 'rb') as stream:
            if MARK not in stream.read(LIMIT + 1):
                return False      # a d3d11.dll that is not a Project BO4 client stays where it is
        try:
            os.stat(KEPT, dir_fd=fd, follow_symlinks=False)
            raise ValueError(tr('Ancien client Black Ops 4 déjà mis de côté ; fichiers préservés', 'Former Black Ops 4 client already set aside; files preserved'))
        except FileNotFoundError:
            pass
        os.rename(OLD, KEPT, src_dir_fd=fd, dst_dir_fd=fd)
        return True
    finally:
        os.close(fd)
