"""The compact catalogue for the interface, by pages, with what the interface reads.

The interface was handed the compact catalogue in one answer: 54 MB of JSON for 52 747 games on a console, encoded
here, decoded and encoded again by Decky, then parsed by Steam's own process. Over half of it was the detail of the
releases of games that are neither installed nor in Steam, and fields saying « no ».

* A page is a few thousand rows, read from the index and let go: no answer holds up the loader or the interface,
  and the whole list is never in memory here.
* A game installed or present in Steam keeps its whole compact row. Any other has its empty fields left out, its
  first release, and the name of each other provider; `source_count` says how many releases there are.
* What was sent is remembered as one print per row (`array`, 16 bytes a game): the next change is sent as the rows
  that changed, whatever the size of the catalogue.

The index and the former whole-list reading (`light_since`) are unchanged.
"""
import asyncio
import json
from array import array

from .catalog_runtime_delta import MAX_CHANGED, MIN_ROWS, _fingerprint, version_for_key
from .catalog_sqlite import MISS, INDEX_SCHEMA, _SQLITE_ERROR, file_key
from .runtime_metrics import count, observed

PAGE_ROWS = 4000
SENT_KEPT = 2


def slim(row):
    """What the interface reads of a game. Idempotent."""
    if row.get('installed') or row.get('steam_appid'):return row
    kept = {name: value for name, value in row.items() if value}
    seen, sources = set(), []
    for position, source in enumerate(row.get('sources') or []):
        provider = source.get('provider')
        if not position:sources.append(source)
        elif provider and provider not in seen:sources.append({'provider': provider})
        seen.add(provider)
    kept['sources'] = sources
    return kept


def _full_row(owner, con, position):
    found = con.execute('select json from games where ord=?', (position,)).fetchone()
    game = json.loads(found[0]) if found else None
    if not isinstance(game, dict):raise ValueError('Invalid index row')
    return owner._light_row(owner._project_catalog_artwork(game))


def indexed_rows(owner, key, start, limit, project=slim):
    """`(total, rows)` of the compact rows `start` to `start + limit` of the catalogue named `key`, or MISS."""
    from .catalog_light_index import light_revision
    if not key or not callable(getattr(owner, '_index_fresh', None)) or owner._index_fresh() != key:return MISS
    try:
        with owner._index_connect() as con:
            con.execute('BEGIN')
            meta = dict(con.execute("select key,value from meta where key in ('file_key','schema','light')"))
            if meta.get('file_key') != key or meta.get('schema') != INDEX_SCHEMA or meta.get('light') != light_revision(owner):return MISS
            total = con.execute('select count(*) from games').fetchone()[0]
            if total != con.execute('select count(*) from light').fetchone()[0]:raise ValueError('Compact rows incomplete')
            rows = []
            for ordinal, raw in con.execute('select ord, json from light where ord>=? and ord<? order by ord', (start, start + limit)).fetchall():
                if ordinal != start + len(rows):raise ValueError('Compact rows out of order')
                row = json.loads(raw) if raw is not None else _full_row(owner, con, ordinal)
                if not isinstance(row, dict):raise ValueError('Invalid compact row')
                rows.append(project(row) if project else row)
            if len(rows) != max(0, min(limit, total - start)) or file_key(owner.store.path) != key:return MISS
            return total, rows
    except (ValueError, TypeError, OSError, _SQLITE_ERROR):
        count('catalog.light_index.fallback')
        return MISS


def each_page(owner, key, project=slim):
    """Every page of the catalogue named `key`; MISS in place of a page the index could not give."""
    start, stop = 0, getattr(owner, 'cancel_event', None)
    while True:
        if stop is not None and stop.is_set():raise asyncio.CancelledError('Catalogue projection stopped')
        page = indexed_rows(owner, key, start, PAGE_ROWS, project)
        yield page
        if page is MISS:return
        start += len(page[1])
        if start >= page[0]:return


def _current(owner):
    try:return file_key(owner.store.path)
    except (OSError, AttributeError, TypeError):return ''


def _prints(rows):
    return array('q', (hash(row.get('id')) for row in rows)), array('q', (_fingerprint(row) for row in rows))


def _remember(owner, version, prints):
    sent = {name: value for name, value in (getattr(owner, '_light_sent', None) or {}).items() if name != version}
    sent[version] = prints
    while len(sent) > SENT_KEPT:sent.pop(next(iter(sent)))
    owner._light_sent = sent


def _changed(owner, known, key):
    """The rows that differ from what was sent as `known`, or None: other games, another order, or too many."""
    held = (getattr(owner, '_light_sent', None) or {}).get(known)
    if not held or len(held[0]) < MIN_ROWS:return None
    changed, now = [], (array('q'), array('q'))
    for page in each_page(owner, key):
        if page is MISS or page[0] != len(held[0]):return None
        start, (ids, prints) = len(now[0]), _prints(page[1])
        if ids != held[0][start:start + len(ids)]:return None
        changed += [row for row, old, new in zip(page[1], held[1][start:], prints) if old != new]
        if len(changed) > MAX_CHANGED:return None
        now[0].extend(ids);now[1].extend(prints)
    _remember(owner, key, now)
    return changed


@observed('catalog.light_projection', memory=True)
def light_page(owner, known='', version='', offset=0):
    """One answer to the interface: unchanged, the rows that changed, or a page (`next` is 0 on the last one).
    `restart`: the catalogue changed since the first page."""
    known, version = str(known or ''), str(version or '')
    try:offset = max(0, int(offset or 0))
    except (TypeError, ValueError):offset = 0
    current = _current(owner)
    if not offset and known and known == current:return {'ok': True, 'version': known, 'unchanged': True}
    if offset and version != (current or version_for_key(None)):return {'ok': True, 'version': current, 'restart': True}
    if not offset and known and current:
        changed = _changed(owner, known, current)
        if changed is not None:return {'ok': True, 'version': current, 'delta': changed, 'total': len(owner._light_sent[current][0])}
    page = indexed_rows(owner, current, offset, PAGE_ROWS)
    if page is MISS:   # No index of the catalogue as it is: from the parsed one, kept from a page to the next
        key, rows = owner._light_snapshot()
        now = version_for_key(key)
        if offset and now != version:return {'ok': True, 'version': now, 'restart': True}
        current, page = now, (len(rows), [slim(dict(row)) for row in rows[offset:offset + PAGE_ROWS]])
    total, rows = page
    following = offset + len(rows)
    going = getattr(owner, '_light_sending', None)
    if not offset:going = (current, (array('q'), array('q')))
    if going and going[0] == current and len(going[1][0]) == offset:
        ids, prints = _prints(rows)
        going = (current, (going[1][0] + ids, going[1][1] + prints))
        owner._light_sending = going if following < total else None
        if following >= total:_remember(owner, current, going[1])
    return {'ok': True, 'version': current, 'rows': rows, 'offset': offset, 'next': following if following < total else 0, 'total': total}
