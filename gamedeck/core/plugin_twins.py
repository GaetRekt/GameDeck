"""Another copy of GameDeck in Decky's plugins folder is set aside at start.

``~/homebrew/plugins/GameDeck.old-<version>/`` (a copy left by an installation done by hand) carried
the same name in its ``plugin.json``. When Decky restarted, it loaded the current version, then found the old folder and loaded it
in its place: the old version ran, and the transfers in progress were no longer listed.

At the very start of the backend, before Decky reaches the other folders, any other folder of the plugins directory
whose ``plugin.json`` is named like this plugin is moved — never deleted — to ``<plugin data>/plugin-backups/``. Only
real folders are looked at (no links), ``plugin.json`` is read with a size bound, and nothing happens outside Decky.
"""
import json
import os
import shutil
import time
from pathlib import Path

MAX_JSON = 64 * 1024
FOLDER = 'plugin-backups'


def _name(folder):
    meta = folder / 'plugin.json'
    try:
        if meta.is_symlink() or not meta.is_file() or meta.stat().st_size > MAX_JSON:
            return None
        return str(json.loads(meta.read_text(encoding='utf-8', errors='replace')).get('name') or '')
    except (OSError, ValueError, AttributeError):
        return None


def twins(plugin_dir):
    """The other folders of the plugins directory that Decky would load under this plugin's name."""
    own = Path(plugin_dir)
    name = _name(own)
    if not name:
        return []
    found = []
    try:
        entries = sorted(os.scandir(own.parent), key=lambda e: e.name)
    except OSError:
        return []
    for entry in entries:
        path = Path(entry.path)
        if entry.is_symlink() or not entry.is_dir(follow_symlinks=False) or path == own or path.resolve() == own.resolve():
            continue
        if _name(path) == name:
            found.append(path)
    return found


def set_aside(plugin_dir, data_dir, now=None):
    """Move every twin to ``<data_dir>/plugin-backups/<folder name>[-<time>]``; returns ``[(folder name, destination)]``."""
    moved = []
    stamp = time.strftime('%Y%m%d-%H%M%S', time.localtime(time.time() if now is None else now))
    for twin in twins(plugin_dir):
        dest_root = Path(data_dir) / FOLDER
        try:
            dest_root.mkdir(parents=True, exist_ok=True)
            dest = dest_root / twin.name
            if dest.exists():
                dest = dest_root / f'{twin.name}-{stamp}'
            shutil.move(str(twin), str(dest))
            moved.append((twin.name, str(dest)))
        except OSError:
            continue
    return moved


def report(app, moved):
    """Say in the plugin's log what was set aside at start."""
    for name, dest in moved or []:
        try:
            app.logs.add('warning', f"Autre copie de GameDeck mise de côté : {name} → {dest} (Decky l'aurait chargée à la place de celle-ci)")
        except Exception:
            pass


__all__ = ['FOLDER', 'report', 'set_aside', 'twins']
