"""Uninstalling a game registered by mistake on the `steam.exe` of
its Wine prefix removed the prefix only — the game's own folder (6.5 GB, the game and Inno's ``unins000``) stayed. Inno
records where it installed in the prefix's registry (``"Inno Setup: App Path"``, under ``…\\Uninstall\\<AppId>_is1``).
That folder is read before the prefix goes, and removed with it only when every guard holds: inside a games root GameDeck
manages (never a root itself, never the home, never GameDeck's data), a real folder holding Inno's uninstaller, and no
other game of the library inside it, around it or equal to it. Read only, bounded; nothing else is touched."""
from __future__ import annotations

import re
from pathlib import Path

from .safety import is_within
from .inno_interrupted import uninstaller_written

_APP_PATH = re.compile(r'^"Inno Setup: App Path"="((?:[^"\\]|\\.)*)"', re.M)
MAX_REGISTRY = 64 * 1024 * 1024


def _registry_paths(prefix: Path):
    out = []
    for base in (prefix / 'pfx', prefix):
        for name in ('system.reg', 'user.reg'):
            f = base / name
            try:
                if f.is_file() and not f.is_symlink() and f.stat().st_size <= MAX_REGISTRY:
                    out.extend(_APP_PATH.findall(f.read_text(encoding='utf-8', errors='ignore')))
            except OSError:
                continue
    return out


def _unix(value: str):
    if '\\x{' in value:
        return None   # Wine's escape of a non-ASCII character: not guessed
    value = value.replace('\\\\', '\\')
    m = re.match(r'^[Zz]:\\(.*)$', value)
    return Path('/' + m.group(1).replace('\\', '/')).resolve() if m else None


def app_dirs(installer, game) -> list:
    """The folders Inno installed this game into, outside its prefix, that may go with it."""
    prefix = str((game or {}).get('prefix') or '')
    if not prefix or str(game.get('runner') or '') not in {'wine', 'proton', 'umu'}:
        return []
    others = []
    for row in installer.library.list():
        if row.get('id') == game.get('id'):
            continue
        others.extend(str(row.get(k)) for k in ('install_dir', 'wrapper_dir', 'prefix') if row.get(k))
    home = Path(str(getattr(installer, 'home', '') or '/nonexistent')).resolve()
    found = []
    for raw in _registry_paths(Path(prefix)):
        path = _unix(raw)
        if (path is None or path in found or path == home or is_within(path, prefix, allow_equal=True)
                or not path.is_dir() or path.is_symlink() or not installer._managed(path) or not uninstaller_written(path)
                or any(is_within(o, path, allow_equal=True) or is_within(path, o, allow_equal=True) for o in others)):
            continue
        found.append(path)
    return found


def remove_dirs(installer, dirs):
    """Removes each folder (same mount-safe removal as the game's own); the first one kept is returned."""
    kept = None
    for path in dirs:
        if not installer._remove_tree(path):
            kept = kept or str(path)
    return kept
