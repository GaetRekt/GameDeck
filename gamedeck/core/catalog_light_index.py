"""The compact projection of the catalogue, kept in its SQLite index.

The interface asks for the whole catalogue in its compact form once after every start of the plugin. That form was
computed from the index by reading every game in full — 156 MB of JSON for 16 000 games on a console, 2.2 to
2.4 s of backend processor — to keep a few dozen short fields of each. The index now holds the compact row of every
game next to the full one, written when the index is built, and the projection reads those.

What a compact row is: ``_light_row(_project_catalog_artwork(game))``. For a game that is not installed that is a
function of its row alone, so it can be written once. An installed game has its update state computed when it is
read (from the releases, as of now): its compact row is not stored, and it is read in full — a dozen games.

The table is an addition to the index, not a new version of it: an index built before it, or by a version that
keeps other fields, is still a valid index and is read as it always was.
"""
import asyncio
import hashlib
import json

from .catalog_sqlite import MISS, INDEX_SCHEMA, _SQLITE_ERROR, _dumps, file_key
from .runtime_metrics import count, span


def light_revision(owner):
    """What the stored rows depend on: the fields kept. A version that keeps others does not read these."""
    fields = json.dumps([list(owner.LIGHT_KEYS), list(owner.LIGHT_SOURCE_KEYS), 'r2'])   # r2: title_year.as_known
    return hashlib.sha256(fields.encode()).hexdigest()[:16]


def _stored(owner, game):
    if game.get('installed'):return None   # its update state belongs to the moment it is read
    return _dumps(owner._light_row(owner._project_catalog_artwork(dict(game))))


def write_light(owner, con, rows):
    """Called while the index is built, on its connection: one compact row per game, in the order of the games."""
    con.execute('create table light(ord integer primary key, json text)')
    con.executemany('insert into light values(?,?)', ((i, _stored(owner, game)) for i, game in enumerate(rows)))
    con.execute('insert into meta values(?,?)', ('light', light_revision(owner)))


def read_light(owner):
    """The compact rows of the current catalogue from the index, with the bytes they weigh as JSON — or MISS, and the
    caller reads every game in full."""
    key = owner._index_fresh()
    if not key:return MISS
    try:
        with owner._index_connect() as con:
            con.execute('BEGIN')
            meta = dict(con.execute("select key,value from meta where key in ('file_key','schema','light')"))
            if meta.get('file_key') != key or meta.get('schema') != INDEX_SCHEMA:return MISS
            if meta.get('light') != light_revision(owner):return MISS
            rows, full, size = [], [], 0
            with span('catalog.light_index', memory=True):
                stop = getattr(owner, 'cancel_event', None)
                for position, (ordinal, raw) in enumerate(con.execute('select ord, json from light order by ord')):
                    if ordinal != position:raise ValueError('Compact rows out of order')
                    if not (position & 1023) and stop is not None and stop.is_set():raise asyncio.CancelledError('Catalogue projection stopped')
                    if raw is None:
                        full.append(position);rows.append(None)
                        continue
                    row = json.loads(raw)
                    if not isinstance(row, dict):raise ValueError('Invalid compact row')
                    rows.append(row);size += len(raw.encode('utf-8'))
                if len(rows) != con.execute('select count(*) from games').fetchone()[0]:raise ValueError('Compact rows incomplete')
                for position in full:
                    found = con.execute('select json from games where ord=?', (position,)).fetchone()
                    game = json.loads(found[0]) if found else None
                    if not isinstance(game, dict):raise ValueError('Invalid index row')
                    rows[position] = owner._light_row(owner._project_catalog_artwork(game))
                    size += len(json.dumps(rows[position], ensure_ascii=False).encode('utf-8','backslashreplace'))
            if file_key(owner.store.path) != key:return MISS
            count('catalog.light_index.read_in_full', len(full))
        return key, rows, size
    except (ValueError, TypeError, OSError, _SQLITE_ERROR):
        count('catalog.light_index.fallback')
        return MISS
