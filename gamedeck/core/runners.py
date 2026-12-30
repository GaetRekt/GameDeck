import os
import shutil
from pathlib import Path


def find_executable(name, home=None):
    """Locate user-facing gaming tools even when Decky's PATH is minimal.

    Decky/plugin_loader can inherit a different PATH from the interactive user.
    UMU in particular officially supports a user install in ~/.local/bin, so a
    plain shutil.which() is not sufficient to decide whether the tool exists.
    """
    from .portable_tool_assets import managed_tool
    managed=managed_tool(home or Path.home(),name)
    if managed and managed.is_file() and not managed.is_symlink() and os.access(managed,os.X_OK):return str(managed)
    found = shutil.which(name)
    if found:
        return found
    home = Path(home or Path.home())
    candidates = (
        home / '.local/bin' / name,
        Path('/usr/local/bin') / name,
        Path('/usr/bin') / name,
        Path('/app/bin') / name,
    )
    for candidate in candidates:
        try:
            if candidate.is_file() and os.access(candidate, os.X_OK):
                return str(candidate)
        except OSError:
            pass
    return None


class RunnerManager:
    def __init__(self, home=None, compat=None):
        self.home = Path(home or Path.home())
        self.compat = compat

    def _find_any(self, *names):
        for name in names:
            found = find_executable(name, self.home)
            if found:
                return found
        return None

    def list(self):
        # Keep integration helpers (Lutris/Flatpak) visible, but do not confuse
        # them with GameDeck's actual launch runners. qBittorrent-nox is the
        # common headless binary used by the managed service.
        return {
            'wine': self._find_any('wine'),
            'umu-run': self._find_any('umu-run'),
            'lutris': self._find_any('lutris'),
            'flatpak': self._find_any('flatpak'),
            'steam': self._find_any('steam'),
            'gamescope': self._find_any('gamescope'),
            'aria2c': self._find_any('aria2c'),
            'qbittorrent': self._find_any('qbittorrent-nox', 'qbittorrent'),
        }

    def recommended(self, compat=None):
        """Return a runner GameDeck can actually launch: native/wine/proton/umu.

        Proton is preferred when a concrete compatibility tool is available.
        UMU comes next because it can choose its own Proton build. Lutris remains
        an optional integration/tool but is never returned as a GameDeck runner.
        """
        manager = compat if compat is not None else self.compat
        tools = []
        if manager is not None:
            try:
                tools = list(manager.discover() or [])
            except Exception:
                tools = []
        if tools:
            return 'proton'
        if self._find_any('umu-run'):
            return 'umu'
        if self._find_any('wine'):
            return 'wine'
        return 'native'
