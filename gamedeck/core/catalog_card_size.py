"""The size a tile of the Catalogue says under its cover: the size of the game, by the same rule as its sheet's
(src/core/storeSourceFacts.ts, `entryDetails`): its whole versions only — never an update laid over it — and none that is under
a tenth of their median (a stub, a wrong page). ``{'min': …, 'max': …}``, or None when no version says its size.

The side table of the browser keeps it beside the game's Steam number: the cards of the online Selection, which never say a
size, take the one of the local catalogue's game of the same number, in one indexed read.
"""
from __future__ import annotations

from contextlib import closing
from typing import Any

PARTS = {'update', 'patch', 'fix', 'crack', 'hotfix'}
SIZE_MAX = 2 ** 50


def _bytes(value: Any) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError, OverflowError):
        return 0
    return number if 0 < number <= SIZE_MAX else 0


def card_size(sources: Any) -> dict | None:
    given = sorted(size for source in (sources if isinstance(sources, list) else []) if isinstance(source, dict)
                   and str(source.get('content_kind') or '').strip().lower() not in PARTS and (size := _bytes(source.get('size_bytes'))))
    if not given:
        return None
    median = given[len(given) // 2]
    sizes = [size for size in given if size * 10 >= median]
    return {'min': sizes[0], **({'max': sizes[-1]} if sizes[-1] > sizes[0] else {})}


def size_columns(sources: Any) -> tuple[int, int]:
    size = card_size(sources) or {}
    return size.get('min', 0), size.get('max', 0)


def store_number(row: dict) -> int:
    """The game's Steam number, 0 without one or when its identity is not sure."""
    try:
        number = int(row.get('store_appid') or 0)
    except (TypeError, ValueError, OverflowError):
        return 0
    return number if 0 < number < 0x80000000 and not row.get('identity_unreliable') else 0


def game_number(row: dict) -> int:
    """Its Steam number, else its IGDB number below zero (a console's game on this PC has no other), 0 for none."""
    number = store_number(row)
    if number or row.get('identity_unreliable'):
        return number
    from .identity_platforms import identity_key
    said = str(row.get('id') or '') if str(row.get('id') or '').startswith('pc:igdb:') else identity_key(row)
    igdb = said.removeprefix('pc:igdb:')
    return -int(igdb) if igdb != said and igdb.isdecimal() and len(igdb) <= 10 else 0


def _cards(value: Any, out: list, depth: int = 0) -> list:
    if depth <= 6:
        if isinstance(value, dict) and 'title' in value and 'store_appid' in value:
            out.append(value)
        else:
            for item in value.values() if isinstance(value, dict) else value if isinstance(value, list) else ():
                if isinstance(item, (dict, list)):
                    _cards(item, out, depth + 1)
    return out


def mark_sizes(catalog: Any, answer: Any) -> Any:
    """Each online card that has none takes the size of the local catalogue's game of its Steam number, or of its IGDB one. Nothing is built nor asked
    for it: without the side table the cards say their year, and the answer that it is not whole yet (`sizes_pending`)."""
    from .catalog_browse import SQLITE_ERROR, _browse_path, _browse_ready, sqlite3
    wanted: dict = {}
    for card in _cards(answer, []):
        number = game_number(card)
        if number and not card.get('size'):
            wanted.setdefault(number, []).append(card)
    key = getattr(catalog, '_index_fresh', lambda: None)() if wanted else None
    if not key or not _browse_ready(catalog, key, build=False):
        if wanted and isinstance(answer, dict):
            answer['sizes_pending'] = True
        return answer
    numbers = list(wanted)[:900]
    try:
        with closing(sqlite3.connect(_browse_path(catalog).absolute().as_uri() + '?mode=ro', uri=True, timeout=2)) as con:
            rows = con.execute('SELECT appid, size_min, size_max FROM browse WHERE pc = 1 AND size_min > 0 AND appid IN (%s) ORDER BY ord DESC'
                               % ','.join('?' * len(numbers)), numbers).fetchall()
    except SQLITE_ERROR:
        return answer
    for number, least, most in rows:   # The first game of a number is written last: it stays
        for card in wanted[number]:
            card['size'] = {'min': least, **({'max': most} if most else {})}
    return answer
