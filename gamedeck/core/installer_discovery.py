"""Executable discovery/ranking for Installer."""
import json
import re
from pathlib import Path
from .safety import is_elf, is_within
from .user_io import safe_read_text
from .installer_shared import SKIP_NAMES, SCRIPT_EXT, HELPER_EXE_RE, MAX_SCAN


class InstallerDiscoveryMixin:
    @staticmethod
    def _gog_primary(root):
        """GOG ships goggame-<id>.info with the official primary play task."""
        root = Path(root)
        for info in sorted(root.glob('goggame-*.info')):
            try:
                doc = json.loads(safe_read_text(info, max_bytes=4*1024*1024, encoding='utf-8', errors='replace'))
            except (OSError, ValueError):
                continue
            tasks = doc.get('playTasks') if isinstance(doc, dict) else None  # untrusted payload JSON
            for task in tasks if isinstance(tasks, list) else []:
                if isinstance(task, dict) and task.get('isPrimary') and task.get('type') == 'FileTask' and task.get('path'):
                    p = (root / str(task['path']).replace('\\', '/'))
                    if not p.is_symlink() and p.is_file() and is_within(p, root):
                        return p
        return None

    def _candidates(self, root):
        root = Path(root)
        items = []
        if not root.is_dir():
            return items
        for i, p in enumerate(root.rglob('*')):
            if i >= MAX_SCAN:
                break
            try:
                if not p.is_file() or p.is_symlink():
                    continue
            except OSError:
                continue
            low = p.name.lower()
            if any(x in low for x in SKIP_NAMES):
                continue
            # os.access(X_OK) is true for every file on NTFS/exFAT mounts: require a real ELF instead.
            if p.suffix.lower() in SCRIPT_EXT or (not p.suffix and is_elf(p)):
                items.append(p)
        preferred = {'start.sh': 0, 'gameinfo': 5}
        # Rank like a human would. An earlier version sorted by depth then by *name length*, so
        # Updater.exe beat HollowKnightRemastered.exe, REDprelauncher.exe beat
        # bin/x64/Cyberpunk2077.exe and config.exe beat Portable.exe. Now: an executable
        # named like the game (folder name) first, helper tools (updater, crash
        # reporter, config, setup, pre-launcher, anti-cheat installer…) last; depth and
        # length only break ties. Nothing is excluded: the user still sees every choice.
        norm = lambda v: re.sub(r'[^a-z0-9]', '', str(v).casefold())
        title = norm(root.name)

        def title_miss(p):
            stem = norm(p.stem)
            return 0 if title and len(stem) >= 3 and (stem in title or (len(title) >= 4 and title in stem)) else 1

        def helper(p):   # By the whole words of the name (« Dispatch », « Observer » are games; « REDprelauncher » a tool)
            from .start_menu_links import tool_program
            return 1 if tool_program(p.stem) else 0
        items.sort(key=lambda p: (preferred.get(p.name.lower(), 1), title_miss(p), helper(p), len(p.relative_to(root).parts), len(p.name), str(p)))
        primary = self._gog_primary(root)
        if primary is not None:
            items = [primary] + [x for x in items if x != primary]
        return items
