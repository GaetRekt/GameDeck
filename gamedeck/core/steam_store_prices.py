"""Today's price of Steam's apps for the tiles of the store (``IStoreBrowseService/GetItems``, no key, 50 apps a question): what a
price or a promotion says under a cover is what the game's sheet says. Kept an hour in memory, never on the disk: a promotion ends."""
import json
import threading
import time
import urllib.parse

from .steam_store_items import API, country

CHUNK, MOST, KEEP_S = 50, 100, 3600
_lock = threading.Lock()
_kept = {}


def _ask(appids, cc):
    from .secure_fetch import fetch_json
    query = {'ids': [{'appid': n} for n in appids], 'context': {'language': 'english', 'country_code': cc}}
    doc, _ = fetch_json(API + '?' + urllib.parse.urlencode({'input_json': json.dumps(query, separators=(',', ':'))}),
                        headers={'Accept': 'application/json'}, timeout=12, max_bytes=2 * 1024 * 1024)
    return ((doc or {}).get('response') or {}).get('store_items') or []


def price_of(item):
    """{'free': True}, {'final', 'initial', 'discount', 'words', 'ends'?}, or {} for a game Steam does not sell."""
    if item.get('is_free') is True:
        return {'free': True}
    best = item.get('best_purchase_option')
    if not isinstance(best, dict):
        return {}
    try:
        final = int(best.get('final_price_in_cents'))
        initial, discount = int(best.get('original_price_in_cents') or final), int(best.get('discount_pct') or 0)
    except (TypeError, ValueError):
        return {}
    words = best.get('formatted_final_price')
    if final <= 0 or not 0 <= discount <= 100 or not isinstance(words, str) or not 0 < len(words) <= 32:
        return {}
    ends = [x.get('discount_end_date') for x in best.get('active_discounts') or [] if isinstance(x, dict)]
    ends = [e for e in ends if isinstance(e, int) and not isinstance(e, bool) and e > 0]
    return {'final': final, 'initial': initial, 'discount': discount, 'words': words, **({'ends': min(ends)} if ends else {})}


def prices(appids, cc='', ask=_ask, clock=time.time):
    """{"<appid>": price} of up to 100 apps; one Steam did not answer about is left out."""
    cc, now, wanted = country(cc), clock(), []
    for value in appids if isinstance(appids, (list, tuple)) else []:
        if isinstance(value, int) and not isinstance(value, bool) and 0 < value < 0x80000000 and value not in wanted:
            wanted.append(value)
    wanted = wanted[:MOST]
    with _lock:
        out = {n: _kept[(cc, n)][1] for n in wanted if (cc, n) in _kept and now - _kept[(cc, n)][0] < KEEP_S}
    missing = [n for n in wanted if n not in out]
    for start in range(0, len(missing), CHUNK):
        chunk = missing[start:start + CHUNK]
        try:
            items = ask(chunk, cc)
        except Exception:  # noqa: BLE001 — a tile without its price says its size
            break
        found = {x.get('appid'): price_of(x) for x in items if isinstance(x, dict) and x.get('appid') in chunk}
        with _lock:
            if len(_kept) > 4000:
                _kept.clear()
            for n, price in found.items():
                _kept[(cc, n)] = (now, price)
        out.update(found)
    # a promotion that ended since it was read says nothing any more
    return {str(n): p for n, p in out.items() if not (p.get('ends') and p['ends'] <= now)}
