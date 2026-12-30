"""The size a tile says for a game no release of the Catalogue gives one for: Steam's « Storage » requirement, as an estimate.

Eight games of the Selection kept their year under the cover where the others said their size: none of the Catalogue's
releases said it. Steam's page of the game says the room it needs (« Storage: 12 GB available space »); the tile says
it as « ≈ 12 Go », an estimate. Steam's pages are read in the background, one a second, by the same reader as the sheets,
never during the call that draws the page; what was read is kept 30 days (a day when Steam said nothing).
"""
from __future__ import annotations

import json
import re
import threading
import time
from pathlib import Path

_LINE = re.compile(r'(?:storage|hard\s*(?:disk|drive)(?:\s*space)?|stockage|espace\s+disque(?:\s+n[ée]cessaire)?)\s*:?\s*(?:</strong>)?\s*'
                   r'(\d+(?:[.,]\d+)?)\s*(tb|to|gb|go|mb|mo)\b', re.I)
_UNIT = {'tb': 1024 ** 4, 'to': 1024 ** 4, 'gb': 1024 ** 3, 'go': 1024 ** 3, 'mb': 1024 ** 2, 'mo': 1024 ** 2}
KEPT, NONE_KEPT, MOST, BATCH = 30 * 86400, 86400, 4096, 12
_LOCK, _RUNNING = threading.Lock(), threading.Event()


def storage(data) -> int:
    """The bytes of Steam's storage requirement (the minimum's, else the recommended one's), 0 when it says none."""
    requirements = data.get('pc_requirements') if isinstance(data, dict) else None
    for part in ('minimum', 'recommended') if isinstance(requirements, dict) else ():
        found = _LINE.search(str(requirements.get(part) or '')[:8000])
        if found:
            amount = float(found.group(1).replace(',', '.')) * _UNIT[found.group(2).lower()]
            if 16 * 1024 ** 2 <= amount <= 4 * 1024 ** 4:
                return int(amount)
    return 0


def _store(app):
    from .store import JsonStore
    store = getattr(app, '_steam_storage_store', None)
    if store is None:
        store = app._steam_storage_store = JsonStore(Path(app.runtime_dir) / 'steam-storage.json', {})
    return store


def _read(app) -> dict:
    try:
        doc = _store(app).load()
    except Exception:
        return {}
    return doc if isinstance(doc, dict) else {}


def known(app, numbers) -> dict:
    """{number: bytes} of what is kept and still fresh; the others are to read."""
    now, doc, out = time.time(), _read(app), {}
    for number in numbers:
        row = doc.get(str(number))
        if isinstance(row, list) and len(row) == 2 and now - float(row[1] or 0) < (KEPT if row[0] else NONE_KEPT):
            out[number] = int(row[0] or 0)
    return out


def mark_estimates(app, answer, cards) -> None:
    """Each card of a Steam number still without a size takes Steam's storage requirement, marked as an estimate."""
    from .catalog_card_size import store_number
    wanted = {}
    for card in cards:
        number = store_number(card)
        if number and not card.get('size'):
            wanted.setdefault(number, []).append(card)
    if not wanted:
        return
    have = known(app, list(wanted))
    for number, size in have.items():
        for card in wanted[number] if size else ():
            card['size'] = {'min': size, 'estimate': True}
    missing = [number for number in wanted if number not in have][:BATCH]
    with _LOCK:
        if not missing or _RUNNING.is_set():
            return
        _RUNNING.set()
    threading.Thread(target=_read_steam, args=(app, missing), name='gamedeck-steam-storage', daemon=True).start()


def _read_steam(app, numbers) -> None:
    from .steam_localized_metadata import localized_game_presentation
    try:
        stop = getattr(app, '_maintenance_stop', None)
        for number in numbers:
            if stop is not None and stop.is_set():
                break
            page = localized_game_presentation(app, number, 'english')
            if page.get('retryable') or page.get('disabled'):
                continue   # not Steam's answer: asked again another time
            size = int((page.get('presentation') or {}).get('steam_storage') or 0) if page.get('ok') else 0

            def keep(doc, number=number, size=size):
                if not isinstance(doc, dict):
                    return {str(number): [size, int(time.time())]}
                doc[str(number)] = [size, int(time.time())]
                for old in sorted(doc, key=lambda k: doc[k][1] if isinstance(doc[k], list) else 0)[:max(0, len(doc) - MOST)]:
                    doc.pop(old, None)
            with _LOCK:
                _store(app).mutate(keep)
    except Exception as exc:
        try:
            from .redaction import redact_text
            app.logs.add('warning', 'steam storage: ' + redact_text(exc))
        except Exception:
            pass
    finally:
        _RUNNING.clear()
