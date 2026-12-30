"""Portrait capsules of recent Steam apps, for store tiles.

Many store tiles showed a game's banner instead of its cover. Steam no longer
serves recent apps' artwork at the fixed `steam/apps/<appid>/library_600x900_2x.jpg`: it lives under a hashed path
(`store_item_assets/steam/apps/<appid>/<hash>/library_capsule_2x.jpg`) that only the store API names. The tile then
fell back to the header or the library hero. IStoreBrowseService/GetItems (no key) names those files; the answers are
cached on disk, an app without a portrait capsule is remembered for a day."""
from __future__ import annotations

import json
import re
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

from .atomic_io import atomic_read_text, atomic_write_text
from .tls_trust import https_context

API = 'https://api.steampowered.com/IStoreBrowseService/GetItems/v1/'
ASSETS = 'https://shared.akamai.steamstatic.com/store_item_assets/'
CHUNK = 50
FOUND_TTL = 14 * 86400
MISSING_TTL = 86400
MAX_ENTRIES = 20000
SAFE_FILE = re.compile(r'^(?:[0-9a-f]{40}/)?(?:library_(?:capsule|600x900)(?:_2x)?\.jpg|portrait\.png)$')
# 2: an older app's portrait is named `portrait.png` (FINAL FANTASY XIII-2, LIGHTNING RETURNS): the « none » answers kept
# before were wrong for those apps, they are asked again once
NAMES = 2
SAFE_FORMAT = re.compile(r'^steam/apps/(\d+)/\$\{FILENAME\}(\?t=\d+)?$')


def _appids(values) -> list[int]:
    out = []
    for value in values if isinstance(values, (list, tuple)) else []:
        try: aid = int(value)
        except (TypeError, ValueError): continue
        if 0 < aid < 0x80000000 and aid not in out: out.append(aid)
    return out


def capsule_url(appid: int, assets: dict) -> str:
    """The portrait capsule an item's assets name, '' when it has none (or an unexpected shape)."""
    if not isinstance(assets, dict): return ''
    name = assets.get('library_capsule_2x') or assets.get('library_capsule') or ''
    match = SAFE_FORMAT.match(str(assets.get('asset_url_format') or ''))
    if not name or not SAFE_FILE.match(str(name)) or not match or int(match.group(1)) != int(appid): return ''
    return ASSETS + f'steam/apps/{int(appid)}/{name}' + (match.group(2) or '')


class SteamStoreCapsules:
    def __init__(self, path: Path, logs=None, opener=None, clock=time.time):
        self.path, self.logs, self.clock = Path(path), logs, clock
        self.opener = opener or (lambda url: urllib.request.urlopen(url, timeout=15, context=https_context()))
        self._lock = threading.Lock()
        self._cache: dict | None = None

    def _load(self) -> dict:
        if self._cache is None:
            try:
                doc = json.loads(atomic_read_text(self.path, encoding='utf-8', max_bytes=8 * 1024 * 1024))
                self._cache = {str(k): v for k, v in doc.items() if isinstance(v, list) and len(v) == 2} if isinstance(doc, dict) else {}
                if not isinstance(doc, dict) or doc.get('_names') != NAMES:
                    self._cache = {k: v for k, v in self._cache.items() if v[0]}
            except Exception:
                self._cache = {}
        return self._cache

    def _fresh(self, row, now) -> bool:
        url, at = row
        return isinstance(at, (int, float)) and now - at < (FOUND_TTL if url else MISSING_TTL)

    def _fetch(self, appids: list[int]) -> dict[int, str]:
        query = {'ids': [{'appid': aid} for aid in appids], 'context': {'language': 'english', 'country_code': 'US'},
                 'data_request': {'include_assets': True}}
        with self.opener(API + '?' + urllib.parse.urlencode({'input_json': json.dumps(query, separators=(',', ':'))})) as reply:
            doc = json.loads(reply.read(4 * 1024 * 1024).decode('utf-8'))
        found = {}
        for item in (doc.get('response') or {}).get('store_items') or []:
            if isinstance(item, dict) and int(item.get('appid') or 0) in appids:
                found[int(item['appid'])] = capsule_url(int(item['appid']), item.get('assets'))
        return found

    def covers(self, appids) -> dict:
        """{"<appid>": url or ''} for up to 100 apps; cached answers first, the rest asked to Steam in chunks. An app Steam
        could not be asked about, and never answered before, is left out: that is not « no capsule »."""
        wanted = _appids(appids)[:100]
        now = self.clock()
        with self._lock:
            cache = self._load()
            missing = [aid for aid in wanted if not (str(aid) in cache and self._fresh(cache[str(aid)], now))]
        fetched = {}
        for start in range(0, len(missing), CHUNK):
            chunk = missing[start:start + CHUNK]
            try:
                answer = self._fetch(chunk)
            except Exception as error:
                if self.logs: self.logs.add('warning', f'Jaquettes Steam : {type(error).__name__}')
                break
            for aid in chunk: fetched[aid] = answer.get(aid, '')
        with self._lock:
            cache = self._load()
            for aid, url in fetched.items(): cache[str(aid)] = [url, now]
            if fetched:
                if len(cache) > MAX_ENTRIES:
                    for key in sorted(cache, key=lambda k: cache[k][1])[:len(cache) - MAX_ENTRIES]: cache.pop(key, None)
                try: atomic_write_text(self.path, json.dumps({'_names': NAMES, **cache}, separators=(',', ':')))
                except Exception: pass
            return {str(aid): cache[str(aid)][0] for aid in wanted if str(aid) in cache}
