"""One file per game with its achievements, the shared part between GameDeck and NovaHome.

``<GameDeck data folder>/achievements/<Steam shortcut AppID>.json`` (Decky's ``DECKY_PLUGIN_RUNTIME_DIR``, so
``~/homebrew/data/GameDeck/achievements/``), written atomically, readable by everyone (0644), JSON:

    {"version": 1, "appid": <shortcut AppID, unsigned>, "steam_appid": <the game's Steam AppID>, "catalog_id": str,
     "title": str, "source": "gse"|"goldberg"|"empress"|"codex"|"rune"|"onlinefix", "language": "french"|"english",
     "definitions": "local"|"steam"|"local+steam"|"none", "total": int, "unlocked": int, "all_unlocked": bool,
     "updated": <epoch s>,
     "items": [{"id": API name, "name": str, "description": str, "hidden": bool, "unlocked": bool, "time": <epoch s|0>,
                "icon": https URL|"", "icon_locked": https URL|"", "percent": float|null,
                "progress": {"current": int, "max": int}|null}]}

``total`` counts the definitions when they are known (else the achievements the file lists); a hidden achievement
still locked has no description. Fields may be added, none will go or change meaning (``version`` says it).
Read only towards the game: this file is GameDeck's, the emulator's file is never written.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from .atomic_io import atomic_write_bytes
from .user_io import safe_read_bytes

VERSION = 1
MAX_ITEMS = 1000


def folder(runtime_dir):
    return Path(runtime_dir) / 'achievements'


def shortcut_appid(value):
    try:
        number = int(value) & 0xFFFFFFFF
    except (TypeError, ValueError):
        return 0
    return number


def path(runtime_dir, appid):
    return folder(runtime_dir) / f'{shortcut_appid(appid)}.json'


def load(runtime_dir, appid):
    try:
        doc = json.loads(safe_read_bytes(path(runtime_dir, appid), max_bytes=8 * 1024 * 1024))
    except (OSError, ValueError, PermissionError):
        return None
    return doc if isinstance(doc, dict) and doc.get('version') == VERSION else None


def save(runtime_dir, record):
    atomic_write_bytes(path(runtime_dir, record['appid']), json.dumps(record, ensure_ascii=False, separators=(',', ':')).encode('utf-8', 'backslashreplace'), 0o644)


def build(info, unlocks, local, steam, language):
    """The record of one game. ``info``: appid, steam_appid, catalog_id, title, source. ``local``/``steam``: definitions."""
    defs = {**{k: dict(v) for k, v in steam.items()}}
    for name, row in local.items():   # the edition's own words first, Steam's to complete them (icons, percentages)
        base = defs.get(name, {})
        defs[name] = {**base, **{k: v for k, v in row.items() if v not in ('', None)}}
    order = sorted(defs, key=lambda n: (local.get(n, {}).get('order', 10 ** 6), steam.get(n, {}).get('order', 10 ** 6)))
    order += [n for n in unlocks if n not in defs]
    items = []
    for name in order[:MAX_ITEMS]:
        d, u = defs.get(name, {}), unlocks.get(name, {})
        unlocked, hidden = bool(u.get('unlocked')), bool(d.get('hidden'))
        items.append({'id': name, 'name': d.get('name') or name, 'description': '' if hidden and not unlocked else d.get('description', ''),
                      'hidden': hidden, 'unlocked': unlocked, 'time': int(u.get('time') or 0) if unlocked else 0,
                      'icon': d.get('icon', ''), 'icon_locked': d.get('icon_locked', ''), 'percent': d.get('percent'),
                      'progress': u.get('progress')})
    got = sum(1 for x in items if x['unlocked'])
    kinds = '+'.join(k for k, v in (('local', local), ('steam', steam)) if v) or 'none'
    return {'version': VERSION, 'appid': shortcut_appid(info.get('appid')), 'steam_appid': int(info.get('steam_appid') or 0),
            'catalog_id': str(info.get('catalog_id') or ''), 'title': str(info.get('title') or '')[:200], 'source': info.get('source') or '',
            'language': language, 'definitions': kinds, 'total': len(items), 'unlocked': got, 'all_unlocked': bool(items) and got == len(items),
            'updated': int(time.time()), 'items': items}


def fresh_unlocks(record, previous, since=0):
    """The achievements unlocked by the session that just ended: those the last record did not have unlocked, or — the
    first time GameDeck reads this game — those whose unlock time is after the session's start."""
    before = {x['id'] for x in (previous or {}).get('items') or [] if x.get('unlocked')}
    if previous:
        return [x for x in record['items'] if x['unlocked'] and x['id'] not in before]
    return [x for x in record['items'] if x['unlocked'] and since and x['time'] >= since - 60]


def same(a, b):
    """Two records say the same thing (the date of writing apart): nothing to write."""
    strip = lambda r: {k: v for k, v in (r or {}).items() if k != 'updated'}
    return strip(a) == strip(b)


def summary(record):
    return {k: record.get(k) for k in ('appid', 'steam_appid', 'catalog_id', 'title', 'source', 'definitions', 'total', 'unlocked', 'all_unlocked', 'updated')}


def index(runtime_dir, limit=500):
    out = []
    try:
        names = sorted(folder(runtime_dir).glob('*.json'))[:limit]
    except OSError:
        return out
    for name in names:
        record = load(runtime_dir, name.stem) if name.stem.isdigit() else None
        if record:
            out.append(summary(record))
    return out
