"""The catalogue rows of the installed games, read without going through the whole catalogue."""
import json
from .catalog_sqlite import MISS, INDEX_SCHEMA, _SQLITE_ERROR, file_key


def installed_rows(catalog, ids):
    """Catalogue rows of the games the library holds, in catalogue order, read by id from the index. The summary
    concerns a dozen games: going through the 16 000 others cost 1.5 s of backend processor after every write to the
    catalogue. MISS — no index for the current catalogue — keeps the complete scan."""
    key=catalog._index_fresh() if ids is not None and callable(getattr(catalog,'_index_fresh',None)) else None
    if not key:return MISS
    try:
        found=[]
        with catalog._index_connect() as con:
            con.execute('BEGIN')
            meta=dict(con.execute("select key,value from meta where key in ('file_key','schema')"))
            if meta.get('file_key')!=key or meta.get('schema')!=INDEX_SCHEMA:return MISS
            for cid in dict.fromkeys(str(x) for x in ids if x):
                for position,raw in con.execute('select ord,json from games where id=? order by ord',(cid,)):
                    row=json.loads(raw)
                    if not isinstance(row,dict):raise ValueError('Invalid index row')
                    found.append((position,row))
            if file_key(catalog.store.path)!=key:return MISS
        return [row for _,row in sorted(found,key=lambda pair:pair[0])]
    except (ValueError,OSError,_SQLITE_ERROR):return MISS
