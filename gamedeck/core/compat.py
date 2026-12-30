import os
import re
from pathlib import Path


class CompatibilityManager:
    # System-wide roots: CachyOS' proton-cachyos package and distro-packaged
    # Proton builds install under /usr/share/steam/compatibilitytools.d.
    SYSTEM_ROOTS = (Path('/usr/share/steam/compatibilitytools.d'), Path('/usr/local/share/steam/compatibilitytools.d'))

    def __init__(self, home):
        self.home = Path(home)

    @staticmethod
    def _key(x):
        n = x['name'].lower()
        nums = tuple(int(v) for v in re.findall(r'\d+', n))
        if n.startswith('ge-proton') or n.startswith('proton-ge') or 'proton-ge' in n:
            family = 4
        elif 'cachyos' in n:
            family = 3
        elif 'experimental' in n:
            family = 2
        elif 'umu' in n:
            family = 1
        else:
            family = 0
        return (family, nums, n)

    def roots(self):
        h = self.home
        return [h / '.steam/root/compatibilitytools.d', h / '.local/share/Steam/compatibilitytools.d',
                h / '.steam/steam/steamapps/common', h / '.local/share/Steam/steamapps/common', *self.SYSTEM_ROOTS]

    def discover(self):
        seen = set()
        out = []
        for root in self.roots():
            try:
                entries = list(root.iterdir()) if root.is_dir() else []
            except OSError:
                continue
            for p in entries:
                try:
                    if not p.is_dir():
                        continue
                    proton = p / 'proton'
                    # Only real Proton builds: a directory merely named "proton…" without a launcher is useless.
                    if not proton.is_file():
                        continue
                    key = str(p.resolve())
                except OSError:
                    continue
                if key in seen:
                    continue
                seen.add(key)
                out.append({'name': p.name, 'path': str(p), 'proton': str(proton)})
        return sorted(out, key=self._key, reverse=True)

    def default(self):
        xs = self.discover()
        return xs[0] if xs else None

    def for_game(self, game):
        """The path of the tool a Proton game starts with, or '': its own, else the default — and another one than
        the default when the game's fix does not start with it (see `proton_generation`)."""
        from .proton_generation import tool_for
        tools = self.discover()
        default = tools[0]['path'] if tools else ''
        tool = str((game or {}).get('compat_tool') or '') or default
        if tool and default and tool != default and os.path.realpath(tool) != os.path.realpath(default):
            return tool      # a tool the player chose for this game
        return tool_for(game, tools) or tool

    def for_umu(self, game):
        """The tool UMU is told to use, or '' for its own: the game's, else an older one when its fix needs it."""
        from .proton_generation import older_installed
        return str((game or {}).get('compat_tool') or '') or older_installed(game, self.discover())
