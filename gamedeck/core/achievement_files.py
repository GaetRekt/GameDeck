"""The achievements a game's Steam emulator keeps on disk, read once after the game ended.

The editions GameDeck installs often carry a Steam emulator instead of Steam: it unlocks the achievements in a small
file of the game's Wine prefix (or of the home, for a native Linux build). Paths and formats, from the code of Hydra
(`find-achievement-files.ts`, `parse-achievement-formats.ts`) and the sources of gbe_fork (`README.release.md`,
`steam_user_stats_achievements.cpp`, `local_storage.cpp`):

* Goldberg, gbe_fork (GSE), EMPRESS — JSON ``{"API_NAME": {"earned": true, "earned_time": 1754144765, "progress": 3,
  "max_progress": 10}}`` (older builds: a list of ``{"name", "earned", "earned_time"}``), in
  ``AppData/Roaming/GSE Saves/<appid>/achievements.json`` (``Goldberg SteamEmu Saves`` before; another folder name when
  ``steam_settings/configs.user.ini`` gives ``saves_folder_name``; beside the DLL when it gives ``local_save_path``),
  ``AppData/Roaming/EMPRESS/remote/<appid>/`` or ``Public/Documents/EMPRESS/<appid>/remote/<appid>/``;
* CODEX, RUNE — ini, one section per achievement: ``Achieved=1``, ``UnlockTime=``, ``CurProgress=``, ``MaxProgress=``
  (and a ``[SteamAchievements]`` section that is no achievement), in ``Public/Documents/Steam/CODEX|RUNE/<appid>/
  achievements.ini`` (CODEX also ``AppData/Roaming/Steam/CODEX``);
* Online-Fix — ini, ``achieved=true`` + ``timestamp=`` or ``Achieved=true`` + ``TimeUnlocked=``, in
  ``Public/Documents/OnlineFix/<appid>/Stats/Achievements.ini`` (or without ``Stats``).

Read only, bounded and without following a final link: nothing here writes, renames or deletes a file of the game, of
its prefix or of the home. The API names are Steam's own, so they match the definitions Steam publishes.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from .safety import safe_id
from .user_io import safe_read_bytes

MAX_FILE = 2 * 1024 * 1024
MAX_WALK = 6000
MAX_DEPTH = 6
JSON_KINDS = ('gse', 'goldberg', 'empress')
_APPID_LINE = re.compile(rb'(?im)^[ \t]*(?:AppId|RealAppId|FakeAppId|SteamAppId)[ \t]*=[ \t]*([0-9]{1,10})')
_INI_VALUE = re.compile(r'(?im)^[ \t]*(local_save_path|saves_folder_name)[ \t]*=[ \t]*(.*?)[ \t]*$')
_SKIP_SECTIONS = {'steamachievements', 'steam', 'stats'}


def _read(path):
    try:
        return safe_read_bytes(path, max_bytes=MAX_FILE)
    except (OSError, ValueError, PermissionError):
        return b''


def _text(data):
    if data[:2] in (b'\xff\xfe', b'\xfe\xff'):
        return data.decode('utf-16', errors='replace')
    return data.decode('utf-8-sig', errors='replace')


def _appid(value):
    try:
        number = int(str(value).strip())
    except (TypeError, ValueError):
        return 0
    return number if 0 < number <= 0xFFFFFFFF else 0


def scan_layout(install_dir):
    """What the game's own folder says, in one bounded walk: the AppIDs it declares and its ``steam_settings``."""
    out = {'appids': [], 'settings': [], 'gse_names': [], 'local_saves': []}
    root = Path(str(install_dir or ''))
    if not install_dir or not root.is_dir():
        return out
    seen, base = 0, len(root.parts)
    for current, dirs, files in os.walk(root, topdown=True, followlinks=False):
        here = Path(current)
        dirs[:] = [d for d in dirs if len(here.parts) - base < MAX_DEPTH and not (here / d).is_symlink()]
        seen += len(files) + len(dirs)
        if here.name.casefold() == 'steam_settings' and len(out['settings']) < 4:
            out['settings'].append(str(here))
            config = _text(_read(here / 'configs.user.ini'))
            for key, value in _INI_VALUE.findall(config):
                if key.casefold() == 'saves_folder_name' and value and '/' not in value and '\\' not in value:
                    out['gse_names'].append(value[:80])
                elif key.casefold() == 'local_save_path' and value:
                    target = (here.parent / value.replace('\\', '/')).resolve()
                    if target.is_relative_to(root.resolve()):
                        out['local_saves'].append(str(target))
        for name in files:
            low = name.casefold()
            if low == 'steam_appid.txt':
                out['appids'].append(_appid(_read(here / name)[:16].decode('ascii', 'ignore')))
            elif low in ('steam_emu.ini', 'onlinefix.ini'):
                out['appids'].extend(_appid(m) for m in _APPID_LINE.findall(_read(here / name)))
        if seen > MAX_WALK:
            break
    out['appids'] = list(dict.fromkeys(a for a in out['appids'] if a))[:8]
    return out


def prefix_drives(game, home):
    """The ``drive_c`` folders of the game's own prefix (GameDeck's ``Prefixes/<id>/{wine,umu,proton}`` or its own)."""
    roots = [Path(str(game['prefix']))] if game.get('prefix') else []
    roots += [Path(home) / 'Games/GameDeck/Prefixes' / safe_id(game.get('id', 'game')) / kind for kind in ('proton', 'umu', 'wine')]
    drives = []
    for root in roots:
        for drive in (root / 'pfx' / 'drive_c', root / 'drive_c'):
            if drive.is_dir() and not drive.is_symlink() and drive not in drives:
                drives.append(drive)
    return drives


def _users(drive):
    try:
        return [p for p in sorted((drive / 'users').iterdir())[:12] if p.name != 'Public' and p.is_dir() and not p.is_symlink()]
    except OSError:
        return []


def bases(drive, gse_names=()):
    """``(kind, folder holding <appid>/, the file's path below <appid>/)`` for every emulator, in one prefix."""
    public = drive / 'users' / 'Public' / 'Documents'
    rows = [('codex', public / 'Steam' / 'CODEX', ('achievements.ini',)), ('rune', public / 'Steam' / 'RUNE', ('achievements.ini',)),
            ('onlinefix', public / 'OnlineFix', ('Stats', 'Achievements.ini')), ('onlinefix', public / 'OnlineFix', ('Achievements.ini',)),
            ('empress', public / 'EMPRESS', ('remote', '{appid}', 'achievements.json'))]
    for user in _users(drive):
        roaming = user / 'AppData' / 'Roaming'
        for name in dict.fromkeys(('GSE Saves', *gse_names)):
            rows.append(('gse', roaming / name, ('achievements.json',)))
        rows += [('goldberg', roaming / 'Goldberg SteamEmu Saves', ('achievements.json',)),
                 ('empress', roaming / 'EMPRESS' / 'remote', ('achievements.json',)), ('codex', roaming / 'Steam' / 'CODEX', ('achievements.ini',))]
    return rows


def _file(base, appid, tail):
    return base.joinpath(str(appid), *(part.replace('{appid}', str(appid)) for part in tail))


def find(game, home, layout):
    """``{'kind', 'path', 'appid'}`` of the newest file of the game's emulator, or None."""
    game = game if isinstance(game, dict) else {}
    layout = layout or {}
    candidates = list(dict.fromkeys([*layout.get('appids', []), _appid((game.get('onlinefix_profile') or {}).get('steam_appid') if isinstance(game.get('onlinefix_profile'), dict) else 0), _appid(game.get('store_appid'))]))
    candidates = [a for a in candidates if a]
    rows = []
    for drive in prefix_drives(game, home):
        rows += bases(drive, layout.get('gse_names') or ())
    shared = []   # native builds: the home's folder is every game's, never guessed from its contents
    if str(game.get('runner') or 'native') == 'native':
        data = Path(home) / '.local' / 'share'
        shared = [('gse', data / name, ('achievements.json',)) for name in dict.fromkeys(('GSE Saves', *(layout.get('gse_names') or ())))]
        shared.append(('goldberg', data / 'Goldberg SteamEmu Saves', ('achievements.json',)))
    local = [('gse', Path(p), ('achievements.json',)) for p in layout.get('local_saves') or ()]
    found = []
    for kind, base, tail in [*local, *rows, *shared]:
        for appid in candidates:
            path = _file(base, appid, tail)
            if path.is_file() and not path.is_symlink():
                found.append((path.stat().st_mtime, kind, path, appid))
    if not found and not candidates:   # a prefix is the game's own: the one AppID folder there is its
        guesses = set()
        for kind, base, tail in rows:
            try:
                names = [p.name for p in sorted(base.iterdir())[:32] if p.name.isdigit()] if base.is_dir() else []
            except OSError:
                names = []
            for name in names:
                path = _file(base, name, tail)
                if path.is_file() and not path.is_symlink():
                    guesses.add(_appid(name)); found.append((path.stat().st_mtime, kind, path, _appid(name)))
        if len(guesses) != 1:
            found = []
    if not found:
        return None
    _, kind, path, appid = max(found, key=lambda row: row[0])
    return {'kind': kind, 'path': str(path), 'appid': appid}


def _seconds(value):
    """An unlock time in seconds. Online-Fix's ``TimeUnlocked`` of seven digits counts thousands of seconds (Hydra)."""
    text = str(value or '').strip()
    try:
        number = int(float(text))
    except (TypeError, ValueError, OverflowError):
        return 0
    if len(text) == 7 and text.isdigit():
        number *= 1000
    while number > 10_000_000_000:
        number //= 1000
    return max(0, number)


def _ini(text):
    sections, name = {}, ''
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line[0] in '#;':
            continue
        if line.startswith('[') and line.endswith(']'):
            name = line[1:-1].strip()[:200]
            sections.setdefault(name, {})
        elif '=' in line and name:
            key, value = line.split('=', 1)
            sections[name][key.strip().casefold()] = value.strip()
    return {k: v for k, v in sections.items() if k.casefold() not in _SKIP_SECTIONS}


def _yes(value):
    return str(value or '').strip().casefold() in ('1', 'true', 'yes')


def _progress(cur, top):
    try:
        cur, top = int(float(cur or 0)), int(float(top or 0))
    except (TypeError, ValueError, OverflowError):
        return None
    return {'current': max(0, cur), 'max': top} if top > 0 else None


def parse(kind, data):
    """``{API name: {'unlocked', 'time', 'progress'}}`` of one file; an unreadable file gives ``{}``."""
    out = {}
    if kind in JSON_KINDS:
        try:
            doc = json.loads(_text(data))
        except ValueError:
            return {}
        rows = [(str(x.get('name') or ''), x) for x in doc if isinstance(x, dict)] if isinstance(doc, list) else list(doc.items()) if isinstance(doc, dict) else []
        for name, row in rows[:2000]:
            if name and isinstance(row, dict):
                earned = bool(row.get('earned'))
                out[name[:200]] = {'unlocked': earned, 'time': _seconds(row.get('earned_time')) if earned else 0,
                                   'progress': _progress(row.get('progress'), row.get('max_progress'))}
        return out
    for name, row in list(_ini(_text(data)).items())[:2000]:
        if kind == 'onlinefix':
            if 'achieved' not in row:
                continue
            unlocked = _yes(row.get('achieved'))
            when = row.get('timestamp') or row.get('timeunlocked') or row.get('unlocktime')
        else:
            if 'achieved' not in row:
                continue
            unlocked, when = _yes(row.get('achieved')), row.get('unlocktime')
        out[name] = {'unlocked': unlocked, 'time': _seconds(when) if unlocked else 0,
                     'progress': _progress(row.get('curprogress'), row.get('maxprogress'))}
    return out


def read(found):
    return parse(found['kind'], _read(found['path'])) if found else {}
