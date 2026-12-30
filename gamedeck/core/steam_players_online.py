"""« 1 234 joueurs en ligne » on a game's page: Steam's public count of the players in that game right now.

``api.steampowered.com/ISteamUserStats/GetNumberOfCurrentPlayers/v1/?appid=`` answers without a key:
``{"response": {"player_count": N, "result": 1}}``. Asked only while a page that shows it is open, for a game whose Steam
AppID is known (a shortcut's own AppID is not one of Steam's), through `secure_fetch` (TLS, size limit) like the other
Steam reads. Each answer is kept ten minutes per AppID in memory — a failure too, so an offline console does not ask
again each time a page opens. Any failure is silent: no count, the line is not shown.
"""
from __future__ import annotations

import threading
import time

ENDPOINT = 'https://api.steampowered.com/ISteamUserStats/GetNumberOfCurrentPlayers/v1/?appid='
KEEP = 600          # seconds an answer (or a failure) is kept for one AppID
LIMIT = 256         # AppIDs remembered at most
_cache = {}         # AppID -> (monotonic time of the answer, count or None)
_lock = threading.Lock()
_gate = threading.Lock()  # one request at a time: two pages of the same game ask Steam once


def _appid(value):
    try:
        appid = int(value or 0)
    except (TypeError, ValueError, OverflowError):
        return 0
    return appid if 0 < appid < 2 ** 31 else 0   # a non-Steam shortcut's AppID has its high bit set


def _count(doc):
    reply = doc.get('response') if isinstance(doc, dict) else None
    if not isinstance(reply, dict) or reply.get('result') != 1:
        return None
    count = reply.get('player_count')
    return count if isinstance(count, int) and not isinstance(count, bool) and count >= 0 else None


def _cached(appid, now):
    with _lock:
        hit = _cache.get(appid)
    return hit if hit and 0 <= now - hit[0] < KEEP else None


def players_online(appid, *, fetch=None, clock=time.monotonic):
    """The number of players in ``appid`` now, or ``None`` (unknown AppID, Steam unreachable, an odd answer)."""
    appid = _appid(appid)
    if not appid:
        return None
    hit = _cached(appid, clock())
    if hit:
        return hit[1]
    with _gate:
        hit = _cached(appid, clock())
        if hit:
            return hit[1]
        if fetch is None:
            from .secure_fetch import fetch_json as fetch
        try:
            doc, _ = fetch(ENDPOINT + str(appid), headers={'User-Agent': 'GameDeck/2.2', 'Accept': 'application/json'},
                           timeout=4, max_bytes=64 * 1024)
            count = _count(doc)
        except Exception:   # offline, refused, malformed: nothing shown, asked again in ten minutes
            count = None
        with _lock:
            _cache.pop(appid, None)
            _cache[appid] = (clock(), count)
            while len(_cache) > LIMIT:
                _cache.pop(next(iter(_cache)))
    return count


def players_online_reply(settings, appid, *, fetch=None, clock=time.monotonic):
    """What the page receives: ``{'ok': True, 'appid', 'count'}``, or ``{'ok': False}`` when there is nothing to show —
    the setting « Joueurs en ligne sur les fiches » off (nothing asked), no Steam AppID, no count."""
    if (settings or {}).get('game_players_online', True) is False:
        return {'ok': False, 'off': True}
    appid = _appid(appid)
    count = players_online(appid, fetch=fetch, clock=clock) if appid else None
    return {'ok': True, 'appid': appid, 'count': count} if count is not None else {'ok': False}
