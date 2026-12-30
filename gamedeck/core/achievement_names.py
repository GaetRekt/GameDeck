"""Names, descriptions and icons of a game's achievements, in the language of Steam (French or English).

Two sources, in this order:
1. the definitions the edition carries itself, ``steam_settings/achievements.json`` of gbe_fork / Goldberg / EMPRESS
   (a list of ``{"name", "displayName", "description", "hidden", "icon", "icon_gray", "unlock_percentage"}``, where
   ``displayName`` and ``description`` are a text or ``{"french": …, "english": …}``);
2. Steam's public definitions, without a key: ``api.steampowered.com/IPlayerService/GetGameAchievements/v1/?appid=
   &language=french|english`` gives, for each API name, its localised name and description (hidden ones included),
   its two icons and its global percentage. Steam Community's page (``steamcommunity.com/stats/<appid>/achievements``)
   lists the names without their API names, so it cannot say which line is which unlock (and now redirects), hence
   this one.

Steam's definitions are fetched at most once per game and language, after a game ended or when its page is open — never
during a game — and kept 30 days (a failure: six hours before trying again). One request at a time, one second apart,
through `secure_fetch` (TLS, size limit), with errors redacted.
"""
from __future__ import annotations

import json
import re
import threading
import time
import urllib.parse
from pathlib import Path

from .atomic_io import atomic_write_bytes
from .i18n import is_french
from .user_io import safe_read_bytes

ENDPOINT = 'https://api.steampowered.com/IPlayerService/GetGameAchievements/v1/?'
ICONS = 'https://cdn.akamai.steamstatic.com/steamcommunity/public/images/apps/{appid}/{icon}'
KEEP, RETRY = 30 * 86400, 6 * 3600
_ICON = re.compile(r'^[A-Za-z0-9_.-]{1,120}\.(?:jpg|jpeg|png)$', re.I)
_gate = threading.Lock()
_last = [0.0]


def steam_language():
    return 'french' if is_french() else 'english'


def _clean(text, limit=400):
    return ' '.join(str(text or '').split())[:limit]


def _localised(value, language):
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        lowered = {str(k).casefold(): v for k, v in value.items() if isinstance(v, str)}
        return lowered.get(language) or lowered.get('english') or next(iter(lowered.values()), '')
    return ''


def _percent(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return round(number, 1) if 0 <= number <= 100 else None


def local_definitions(settings_dirs, language):
    """``{API name: {...}}`` from the first ``steam_settings/achievements.json`` of the game, else ``{}``."""
    for folder in settings_dirs or ():
        try:
            doc = json.loads(safe_read_bytes(Path(folder) / 'achievements.json', max_bytes=4 * 1024 * 1024).decode('utf-8-sig', 'replace'))
        except (OSError, ValueError, PermissionError):
            continue
        out = {}
        for order, row in enumerate(doc if isinstance(doc, list) else []):
            name = str(row.get('name') or '')[:200] if isinstance(row, dict) else ''
            if name:
                out[name] = {'name': _clean(_localised(row.get('displayName'), language), 200), 'order': order,
                             'description': _clean(_localised(row.get('description'), language)),
                             'hidden': str(row.get('hidden') or '0').strip() not in ('0', 'false', 'False', ''),
                             'percent': _percent(row.get('unlock_percentage'))}
        if out:
            return out
    return {}


def _parse_steam(doc, appid):
    rows = ((doc or {}).get('response') or {}).get('achievements') if isinstance(doc, dict) else None
    out = {}
    for order, row in enumerate(rows if isinstance(rows, list) else []):
        name = str(row.get('internal_name') or '')[:200] if isinstance(row, dict) else ''
        if not name:
            continue
        icon = lambda key: ICONS.format(appid=appid, icon=row[key]) if _ICON.match(str(row.get(key) or '')) else ''
        out[name] = {'name': _clean(row.get('localized_name'), 200), 'description': _clean(row.get('localized_desc')),
                     'hidden': bool(row.get('hidden')), 'icon': icon('icon'), 'icon_locked': icon('icon_gray'),
                     'percent': _percent(row.get('player_percent_unlocked')), 'order': order}
    return out


def _cache_file(folder, appid, language):
    return Path(folder) / 'definitions' / f'{int(appid)}-{language}.json'


def cached(folder, appid, language):
    """``(definitions, whether a fetch is due)`` from the cache alone."""
    try:
        doc = json.loads(safe_read_bytes(_cache_file(folder, appid, language), max_bytes=4 * 1024 * 1024))
    except (OSError, ValueError, PermissionError):
        return {}, True
    age = time.time() - float(doc.get('at') or 0)
    items = doc.get('items') if isinstance(doc.get('items'), dict) else {}
    return items, age > (KEEP if doc.get('ok') else RETRY)


def steam_definitions(folder, appid, language, *, network=True, fetch=None):
    """Steam's definitions of ``appid`` in ``language``: from the cache, or fetched once when ``network`` allows it."""
    appid = int(appid or 0)
    if appid <= 0:
        return {}
    items, due = cached(folder, appid, language)
    if not due or not network:
        return items
    if fetch is None:
        from .secure_fetch import fetch_json as fetch
    ok = False
    with _gate:
        time.sleep(max(0.0, 1.0 - (time.monotonic() - _last[0])))
        try:
            doc, _ = fetch(ENDPOINT + urllib.parse.urlencode({'appid': appid, 'language': language}),
                           headers={'User-Agent': 'GameDeck/2.2', 'Accept': 'application/json'}, timeout=6, max_bytes=2 * 1024 * 1024)
            fresh = _parse_steam(doc, appid)
            ok = isinstance(doc, dict) and isinstance(doc.get('response'), dict)
            items = fresh or items
        except Exception:   # offline, refused, malformed: the cache stays, retried in six hours
            ok = False
        finally:
            _last[0] = time.monotonic()
    try:
        atomic_write_bytes(_cache_file(folder, appid, language), json.dumps({'at': time.time(), 'ok': ok, 'items': items}).encode(), 0o644)
    except OSError:
        pass
    return items
