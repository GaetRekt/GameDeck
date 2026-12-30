"""Compact reductions from one validated SQLite snapshot; rich rows never accumulate."""
import asyncio, json
from .catalog_steady import filled, steadily
from .catalog_sqlite import MISS, INDEX_SCHEMA, _SQLITE_ERROR, file_key
from .runtime_metrics import count, span


MAX_RETAINED_ROWS = 200000
MAX_RETAINED_BYTES = 32*1024*1024


@filled
def reduce_index(owner, state, accept, *, project=True):
    key = owner._index_fresh()
    if not key:return MISS
    try:
        with owner._index_connect() as con:
            con.execute('BEGIN')
            meta = dict(con.execute("select key,value from meta where key in ('file_key','schema')"))
            if meta.get('file_key') != key or meta.get('schema') != INDEX_SCHEMA:return MISS
            scanned = 0
            with span('catalog.index_projection', memory=True):
                for raw, in con.execute('select json from games order by ord'):
                    stop = getattr(owner,'cancel_event',None)
                    if stop is not None and stop.is_set():raise asyncio.CancelledError('Catalogue projection stopped')
                    row = json.loads(raw)
                    if not isinstance(row, dict):raise ValueError('Invalid index row')
                    if project:owner._project_catalog_artwork(row)
                    accept(state, row)
                    scanned += 1
                if file_key(owner.store.path) != key:return MISS
            count('catalog.index_projection.rows', scanned)
        return key, state
    except (ValueError, OSError, _SQLITE_ERROR):
        count('catalog.index_projection.fallback')
        return MISS


def indexed_light(owner):
    # Only compact values survive this function. A changed catalogue replaces the
    # single preview; history stores fingerprints, never former rich snapshots.
    saved = getattr(owner, '_indexed_light', None)
    if saved and saved['key'] != owner._file_identity():
        from .catalog_runtime_delta import remember_light_snapshot
        remember_light_snapshot(owner, {'key':saved['key'], 'light':saved['rows']})
    key = owner._index_fresh()
    if not key:return MISS
    if saved and saved['version'] == key:
        # Validate the actual SQLite snapshot too: the cached file key alone cannot
        # certify an index replaced/corrupted after its first successful read.
        try:
            with owner._index_connect() as con:
                con.execute('BEGIN')
                meta = dict(con.execute("select key,value from meta where key in ('file_key','schema')"))
                if meta.get('file_key') == key and meta.get('schema') == INDEX_SCHEMA and file_key(owner.store.path) == key:
                    count('catalog.index_light_cache_hit')
                    return saved['key'],saved['rows']
        except (OSError, _SQLITE_ERROR):pass
    from .catalog_light_index import read_light
    value = read_light(owner)  # the compact rows the index holds; an index without them is read in full, as before
    size = None if value is MISS else value[2]
    if value is MISS:value = reduce_index(owner, [], lambda rows, row: rows.append(owner._light_row(row)))
    if value is MISS:return MISS
    key, rows = value[:2]
    from .catalog_runtime_delta import remember_light_snapshot
    if saved:remember_light_snapshot(owner, {'key':saved['key'], 'light':saved['rows']})
    # Budget limits retention, never the complete public result.
    if size is None:size = sum(len(json.dumps(row,ensure_ascii=False).encode('utf-8','backslashreplace')) for row in rows)
    cacheable = len(rows) <= MAX_RETAINED_ROWS and size <= MAX_RETAINED_BYTES
    snapshot = {'key':tuple(int(x) for x in key.split('-')), 'version':key, 'rows':rows}
    owner._indexed_light = snapshot if cacheable else None
    return snapshot['key'],rows


@steadily
def index_metadata(owner):
    if not callable(getattr(owner,'_index_fresh',None)):return MISS
    key=owner._index_fresh()
    if not key:return MISS
    try:
        with owner._index_connect() as con:
            con.execute('BEGIN')
            meta=dict(con.execute("select key,value from meta where key in ('file_key','schema','info')"))
            if meta.get('file_key')!=key or meta.get('schema')!=INDEX_SCHEMA:return MISS
            raw=meta['info']
            if not isinstance(raw,str) or len(raw.encode('utf-8'))>2*1024*1024:return MISS
            info=json.loads(raw)
            if not isinstance(info,dict) or not isinstance(info.get('providers'),dict) or file_key(owner.store.path)!=key:return MISS
            return info
    except (KeyError,ValueError,OSError,_SQLITE_ERROR):return MISS
