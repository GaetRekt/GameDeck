"""The index of a catalogue that differs from the indexed one by a few games, made from that index.

Building an index is reducing every title, every release and every game to what is looked up: 25 s for 52 000 games on
a console. When a game was added, or given another Store page or picture, all of it but that game is what the index in
use already holds. That index is copied (at once, where the file system shares blocks) and only what depends on
the changed games is written again: their own rows, and the short tables that follow from a whole pass over the
catalogue — who answers for a Store page, the shared identifiers, the counts — computed anew.

`derive` answers False, and the index is built in full, whenever this would not be exact: games removed or in
another order, tables of another revision, too many changes.
"""
import os
import shutil
import sqlite3
import time
from contextlib import closing

from .catalog_sqlite import INDEX_SCHEMA, _SQLITE_ERROR, _dumps

MOST = 2000


def _copy(source, target):
    """A copy that shares its blocks with the original where the file system can."""
    try:
        with open(source, 'rb') as read, open(target, 'wb') as write:
            left = os.fstat(read.fileno()).st_size
            while left > 0:
                done = os.copy_file_range(read.fileno(), write.fileno(), left)
                if not done:raise OSError('short copy')
                left -= done
    except (OSError, AttributeError):shutil.copyfile(source, target)
    os.chmod(target, 0o600)


def _positions(con, rows, touched, installs):
    """The ordinals to write again, or None when the games are not the indexed ones followed by new ones."""
    known = [cid for cid, in con.execute('select id from games order by ord')]
    if len(rows) < len(known) or any(cid != str(row.get('id') or '') for cid, row in zip(known, rows)):return None
    changed = {i for i, row in enumerate(rows) if i >= len(known) or row.get('id') in touched or row.get('installed')} | installs
    return sorted(changed) if len(changed) <= MOST else None


def _revisions(catalog):
    from .catalog_light_index import light_revision
    from .catalog_presence_index import presence_revision
    from .catalog_state_index import TIES_REVISION
    from .catalog_title_index import titles_revision
    return {'schema': INDEX_SCHEMA, 'light': light_revision(catalog), 'titles': titles_revision(),
            'presence': presence_revision(catalog), 'ties': TIES_REVISION}


def derive(catalog, key, cache, home, base, touched):
    """Write the index of `cache`, named `key`, where the catalogue looks for it, from the one of `base` in `home`."""
    used, browsed = home
    target = catalog._index_path()
    try:
        _copy(used, target)
        with closing(sqlite3.connect(str(target), isolation_level=None)) as con:
            if not _change(catalog, con, key, cache, base, {str(cid) for cid in touched}):raise ValueError('Not derived')
            catalog._idx_key = key
        from .atomic_io import take_folder_owner
        take_folder_owner(target)
        if not _browse(catalog, key, cache['rows'], browsed, base, {str(cid) for cid in touched}):
            from .catalog_browse import build_browse_with_index
            build_browse_with_index(catalog, key, cache['rows'])
        return True
    except (_SQLITE_ERROR, OSError, ValueError, TypeError, KeyError):
        catalog._idx_key = None
        for path in (target, target.with_name(target.name + '-journal')):
            try:path.unlink(missing_ok=True)
            except OSError:pass
        return False


def _change(catalog, con, key, cache, base, touched):
    from . import catalog_light_index as light, catalog_presence_index as presence, catalog_state_index as state, catalog_title_index as titles
    rows, revisions = cache['rows'], _revisions(catalog)
    con.execute('pragma journal_mode=off');con.execute('pragma synchronous=off')
    meta = dict(con.execute('select key,value from meta'))
    if meta.get('file_key') != base or any(meta.get(name) != value for name, value in revisions.items()):return False
    ordinals = _positions(con, rows, touched, {i for i, in con.execute('select ord from presence')})
    if ordinals is None:return False
    con.execute('begin')
    con.executemany('insert or replace into games values(?,?,?)', ((i, str(rows[i].get('id') or ''), _dumps(rows[i])) for i in ordinals))
    con.executemany('insert or replace into light values(?,?)', ((i, light._stored(catalog, rows[i])) for i in ordinals))
    con.executemany('insert or replace into titles values(?,?)', ((i, titles._stored(rows[i])) for i in ordinals))
    con.execute('create temp table again(ord integer primary key)')
    con.executemany('insert into again values(?)', ((i,) for i in ordinals))
    con.execute('delete from refs where ord in (select ord from again)')
    con.executemany('insert into refs values(?,?,?)', presence.reference_rows((i, rows[i]) for i in ordinals))
    plain = presence.not_installed(catalog)
    con.execute('delete from presence')
    con.executemany('insert into presence values(?)', ((i,) for i, game in enumerate(rows) if catalog._install_state(game) != plain))
    stores, appids, info = catalog._index_answers(cache)
    con.execute('delete from store_map');con.executemany('insert into store_map values(?,?)', stores)
    con.execute('delete from appid_map');con.executemany('insert into appid_map values(?,?)', appids)
    con.execute('delete from ties');con.executemany('insert into ties values(?,?)', state.shared_identifiers(catalog, rows))
    con.executemany('insert or replace into meta values(?,?)', [('file_key', key), ('info', _dumps(info)), ('built_at', str(int(time.time())))])
    con.execute('commit')
    return True


def _browse(catalog, key, rows, used, base, touched):
    """The Store's filter table, the same way. False: it is built in full."""
    from .catalog_browse import BROWSE_SCHEMA, _browse_path, _filter_row
    target = _browse_path(catalog)
    try:
        _copy(used, target)
        with closing(sqlite3.connect(str(target), isolation_level=None)) as con:
            con.execute('pragma journal_mode=off');con.execute('pragma synchronous=off')
            meta = dict(con.execute('select key,value from meta'))
            if meta.get('file_key') != base or meta.get('schema') != BROWSE_SCHEMA:raise ValueError('Another table')
            known = dict(con.execute('select ord,installed from browse'))
            again = [i for i, row in enumerate(rows) if row.get('id') and (i not in known or str(row['id']) in touched or row.get('installed') or known[i])]
            con.execute('begin')
            for i in again:
                row = _filter_row(i, rows[i])
                con.execute(f"insert or replace into browse values({','.join('?' * len(row))})", row)
            con.execute("update meta set value=? where key='file_key'", (key,))
            con.execute('commit')
        from .atomic_io import take_folder_owner
        take_folder_owner(target)
        catalog._gd_browse_key = key
        return True
    except (_SQLITE_ERROR, OSError, ValueError, TypeError, KeyError):
        for path in (target, target.with_name(target.name + '-journal')):
            try:path.unlink(missing_ok=True)
            except OSError:pass
        return False
