"""The saves of a game that runs under a Steam emulator.

A game of the catalogue is often given with a Steam emulator beside its ``steam_api(64).dll`` — gbe_fork (« GSE »),
Goldberg, EMPRESS, CODEX, RUNE, Online-Fix. Its saves are then not where Ludusavi's manifest looks for the game (Steam's
``userdata``), but in the emulator's own folder, named by the game's Steam number: 007 First Light kept its parts in
``AppData/Roaming/GSE Saves/<app>/remote/KntSlotSaveFile-*`` while its Ludusavi entry said ``files: []`` — « Pas encore de
partie » was a lie.

When a game is installed (and at each of GameDeck's syncs with Ludusavi, ludusavi_sync.wanted), its folder is read once —
a bounded walk, kept while the folder does not change — for the emulator's marks: ``steam_appid.txt`` (beside the dll or
in ``steam_settings/``), an emulator's ``.ini`` with ``AppId=``, and gbe's ``local_save.txt`` (saves kept in the game's own
folder). Each Steam number found gives the emulators' save folders, written the way Ludusavi resolves them inside the
game's Wine prefix (``<winAppData>``, ``<winPublic>``) and in a Linux home (``<xdgData>``): a folder that does not exist is
nothing to Ludusavi. A game with no mark gets no rule: its folder stays « not covered » when Ludusavi finds nothing,
never « no save yet » (domains/saves_health)."""
from __future__ import annotations

import os
import re
from pathlib import Path

MAX_DEPTH = 4
MAX_ENTRIES = 4000
_APPID = re.compile(r'^\s*(\d{2,10})\s*$')
_INI_APPID = re.compile(r'^\s*app_?id\s*=\s*(\d{2,10})\s*$', re.I | re.M)
_DLLS = {'steam_api.dll', 'steam_api64.dll', 'libsteam_api.so'}
_INIS = {'steam_emu.ini', 'empress.ini', 'codex.ini', 'rune.ini', 'cream_api.ini', 'onlinefix.ini', 'configs.main.ini', 'configs.app.ini', 'steam_interfaces.ini'}
# where each emulator keeps a game's saves, by its Steam number (Ludusavi's placeholders)
EMULATOR_FOLDERS = (
    '<winAppData>/GSE Saves/{app}',                      # gbe_fork
    '<winAppData>/Goldberg SteamEmu Saves/{app}',        # Goldberg
    '<winAppData>/EMPRESS/{app}',
    '<winPublic>/Documents/EMPRESS/{app}',
    '<winPublic>/Documents/Steam/CODEX/{app}',
    '<winPublic>/Documents/Steam/RUNE/{app}',
    '<winPublic>/Documents/OnlineFix/{app}',
    '<xdgData>/GSE Saves/{app}',                         # a Linux build under gbe_fork
    '<xdgData>/Goldberg SteamEmu Saves/{app}',
)
_cache: dict = {}


def _read(path: Path, limit: int = 4096) -> str:
    try:
        with open(path, 'rb') as handle:
            return handle.read(limit).decode('utf-8', 'replace')
    except OSError:
        return ''


def marks(install_dir) -> dict:
    """``{'apps': [Steam numbers], 'local': [absolute save folders]}`` read in ``install_dir`` (bounded walk, no link
    followed, nothing written)."""
    apps, local = [], []
    try:
        root = Path(install_dir)
        if not root.is_absolute() or not root.is_dir():
            return {'apps': [], 'local': []}
    except (OSError, TypeError, ValueError):
        return {'apps': [], 'local': []}
    seen = 0
    for here, dirs, files in os.walk(root, followlinks=False):
        depth = len(Path(here).relative_to(root).parts)
        if depth >= MAX_DEPTH:
            dirs[:] = []
        seen += len(dirs) + len(files)
        names = {f.lower(): f for f in files}
        emulated = bool(_DLLS & set(names)) or Path(here).name.lower() == 'steam_settings'
        if emulated or 'steam_appid.txt' in names:
            if 'steam_appid.txt' in names:
                m = _APPID.match(_read(Path(here) / names['steam_appid.txt'], 64))
                if m and m.group(1) not in apps:
                    apps.append(m.group(1))
            for low, name in names.items():
                if low in _INIS:
                    for found in _INI_APPID.findall(_read(Path(here) / name)):
                        if found not in apps:
                            apps.append(found)
            if 'local_save.txt' in names:   # gbe / Goldberg: the saves in the game's folder, relative to the dll's
                rel = _read(Path(here) / names['local_save.txt'], 512).strip().splitlines()[:1]
                base = Path(here).parent if Path(here).name.lower() == 'steam_settings' else Path(here)
                if rel and rel[0].strip() and not Path(rel[0].strip()).is_absolute() and '..' not in Path(rel[0].strip()).parts:
                    folder = str(base / rel[0].strip())
                    if folder not in local:
                        local.append(folder)
        if seen > MAX_ENTRIES:
            break
    return {'apps': apps[:4], 'local': local[:4]}


def save_files(install_dir, shortcuts=()) -> list[str]:
    """The save folders Ludusavi is told for a game installed in ``install_dir`` under a Steam emulator, or [] (no mark).
    Started from a Steam shortcut, an emulator names its folder by the number Steam gives the
    game it starts (``SteamAppId``, the shortcut's own number) rather than by ``steam_appid.txt`` — 007 First Light kept its
    parts in ``GSE Saves/<its shortcut's number>/remote``, not under 3768760. ``shortcuts``: the game's shortcut numbers,
    added to the numbers read in the folder (only when the folder has an emulator's marks). Kept while the folder's own
    time does not change: a sync after each session reads nothing again."""
    extra = tuple(str(int(n)) for n in shortcuts if str(n).isdigit())[:4]
    try:
        key = (str(install_dir), os.stat(install_dir).st_mtime_ns, extra)
    except (OSError, TypeError, ValueError):
        return []
    if key in _cache:
        return list(_cache[key])
    found = marks(install_dir)
    apps = list(found['apps'])
    if apps or found['local']:
        apps += [n for n in extra if n not in apps]
    files = [folder.format(app=app) for app in apps for folder in EMULATOR_FOLDERS] + found['local']
    if len(_cache) > 256:
        _cache.clear()
    _cache[key] = tuple(files)
    return files
