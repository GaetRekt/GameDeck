"""One game's row of the catalogue index, changed in place.

The index describes one catalogue file, named by the identity of that file. What is kept beside the catalogue for a
game (`catalog_sessions`) changes what readers must get for that game; the catalogue file itself is not written. So
the file is given a new date — everything keyed on its identity looks again, which every cache already knows how to
do — and the index is carried over to the new identity instead of being built again: the game's row rewritten and
the key replaced, in one transaction. What takes seconds to build and does not depend on a session is carried over
the same way (the Store's filter table, the titles the search compares, the summaries); what does depend on it is
corrected: the compact rows the interface asks for, and the parsed catalogue when the service holds one — as a new
one that shares every game but that one, so that a reader in the middle of the former sees nothing change.

Whatever fails here, a reader is never given a stale answer as a current one: at worst the index no longer matches
the file and is built again, as after any write of the catalogue.

The transaction keeps SQLite's rollback journal, so a power cut leaves the index whole. A journal left behind by one
is never applied to an index built since: before writing, a journal found next to the index means the index is not
trusted — it is removed with it, and built again.
"""
import json
import os
import threading
import time
from contextlib import closing

from .catalog_sqlite import INDEX_SCHEMA, _BUILD_LOCK, _SQLITE_ERROR, _dumps, file_key, sqlite3

WAIT_S = 5.0      # for a reader that holds the index while the row is written
BUILD_WAIT_S = 0.25
STEP_NS = 2 * 10**9
REMOVED = object()    # in a game's fields: this one is taken away (never written anywhere: the catalogue file is not our record)
_GIVEN = {}           # the last date this process gave each catalogue file (`_later`)
_GIVEN_LOCK = threading.Lock()


def _named_after(read):
    """The date in the name of the catalogue file an index or a side table found on disk describes; 0 when there
    is none. `read()` gives that name ('inode-date-size')."""
    try:return int(str(read() or '').split('-')[1])
    except Exception:return 0     # whatever is there: this only pushes a date further


def _index_name(catalog):
    with catalog._index_connect() as con:
        found = con.execute("select value from meta where key='file_key'").fetchone()
    return found[0] if found else ''


def _later(catalog, path, before):
    """An even second no state of this catalogue file was named after: later than the file's date and than now —
    every file system keeps it as it is given — and later than every date this process already gave the file, and
    than the one in the name of the index and of the Store's filter table found on disk.

    Without the last two (as formerly): a file written anew has « now » for its date, which is earlier than a date
    given it a moment before; changed again within the same two seconds, with an inode the file system uses again
    and a size that did not change, it got the very identity of an earlier state — and what was kept for that state
    (a parsed catalogue, an index being built from it) was taken for the current one. Measured:
    962 identities out of 2 800 given twice in quick sequences of changes and writes."""
    from .catalog_browse import _browse_key, _browse_path
    described = max(_named_after(lambda: _index_name(catalog)), _named_after(lambda: _browse_key(_browse_path(catalog))))
    with _GIVEN_LOCK:
        key = str(path)
        stamp = (max(before.st_mtime_ns, time.time_ns(), _GIVEN.pop(key, 0), described) // STEP_NS + 1) * STEP_NS
        _GIVEN[key] = stamp
        while len(_GIVEN) > 256:_GIVEN.pop(next(iter(_GIVEN)))
    return stamp


def _put(game, fields):
    """`fields` put on a game, in place."""
    for name, value in fields.items():
        if value is REMOVED:game.pop(name, None)
        else:game[name] = value
    return game


def left_journal(db):
    return db.with_name(db.name + '-journal')


def _writable(db):
    """A connection that writes the index, or None when a journal was left next to it by an interrupted write."""
    if left_journal(db).exists():return None
    return closing(sqlite3.connect(str(db), timeout=WAIT_S, isolation_level=None))


def _rewrite(catalog, db, old, new, changes, installs=False):
    """The rows of each game of `changes` ({id: fields}) with its fields put on them and the index named `new`, in
    one transaction. Returns [(ord, game)…]; raises when the index is not the one of `old`. `installs`: the fields
    are the installed state of the game, which other tables of the index are derived from (`catalog_state_index`)."""
    from .catalog_light_index import _stored, light_revision
    opened = _writable(db)
    if opened is None:raise ValueError('A journal was left next to the index')
    with opened as con:
        con.execute('BEGIN IMMEDIATE')
        try:
            meta = dict(con.execute("select key,value from meta where key in ('file_key','schema','light')"))
            if meta.get('file_key') != old or meta.get('schema') != INDEX_SCHEMA:raise ValueError('The index describes another file')
            light = meta.get('light') == light_revision(catalog)
            changed = []
            for catalog_id, fields in changes.items():
                for ordinal, raw in con.execute('select ord, json from games where id=? order by ord', (str(catalog_id),)).fetchall():
                    game = json.loads(raw)
                    if not isinstance(game, dict):raise ValueError('Not a game')
                    before = dict(game) if installs else None
                    _put(game, fields)
                    if installs:
                        from .catalog_state_index import follow
                        follow(catalog, con, ordinal, before, game)
                    con.execute('update games set json=? where ord=?', (_dumps(game), ordinal))
                    if light:con.execute('update light set json=? where ord=?', (_stored(catalog, game), ordinal))
                    changed.append((ordinal, game))
            con.execute("update meta set value=? where key='file_key'", (new,))
            con.execute('COMMIT')
            return changed
        except BaseException:
            try:con.execute('ROLLBACK')
            except _SQLITE_ERROR:pass
            raise


def _rename(db, old, new, filters=()):
    """An index or side table named `old` becomes `new`; False when it could not be done. `filters`: for the Store's
    filter table, its rows to write again — the place, then `catalog_browse.FILTERS`, as it keeps them."""
    from .catalog_browse import UPDATE_FILTERS
    try:
        opened = _writable(db)
        if opened is None:return False
        with opened as con:
            con.execute('BEGIN IMMEDIATE')
            done = con.execute("update meta set value=? where key='file_key' and value=?", (new, old)).rowcount == 1
            if done:
                for row in filters:con.execute(UPDATE_FILTERS, (*row[1:], row[0]))
            con.execute('COMMIT' if done else 'ROLLBACK')
            return done
    except (_SQLITE_ERROR, OSError, ValueError):return False


def _carry_caches(catalog, old, new, was, now, changed):
    """What was computed for the catalogue file as it was named, and does not depend on a session, is the same for
    the file as it is named now. Each value is replaced, never modified: a reader holding the former keeps it."""
    titles = getattr(catalog, '_title_index', None)
    if titles and titles[0] == old:catalog._title_index = (new, titles[1], titles[2])
    for name in ('_overview_preview', '_updates_preview'):
        saved = getattr(catalog, name, None)
        if isinstance(saved, dict) and saved.get('key') == was:setattr(catalog, name, {**saved, 'key': now})
    try:
        from .catalog_browse import _browse_path, _filter_row
        # The table on disk, whether or not this run of the plugin has used it yet: renamed only if it is the one
        # of the catalogue as it was named. The rows of the games that changed are written again: what a sheet found
        # of a game can be its genres, which the Store filters on.
        table = _browse_path(catalog)
        catalog._gd_browse_key = new if table.is_file() and _rename(table, old, new, [_filter_row(ordinal, game) for ordinal, game in changed]) else None
    except Exception:catalog._gd_browse_key = None
    compact = getattr(catalog, '_indexed_light', None)
    if isinstance(compact, dict) and compact.get('version') == old:
        try:
            from .catalog_runtime_delta import remember_light_snapshot
            remember_light_snapshot(catalog, {'key': compact['key'], 'light': compact['rows']})   # so that the interface is sent the changed rows only
            rows = list(compact['rows'])
            for ordinal, game in changed:rows[ordinal] = catalog._light_row(catalog._project_catalog_artwork(dict(game)))
            catalog._indexed_light = {'key': now, 'version': new, 'rows': rows}
        except Exception:catalog._indexed_light = None


def _parsed_anew(catalog, was, now, changes):
    """The parsed catalogue the service holds for the file as it was named, as one for the file as it is named now:
    the same games, the rows of the games of `changes` replaced by rows that carry their fields. Nothing a reader
    holds is modified. Returns it, or None when the service holds none for that file."""
    held = getattr(catalog, '_rc', None)
    if not isinstance(held, dict) or held.get('key') != was or was is None:return None
    try:
        rows, replaced = list(held['rows']), {}
        compact = list(held['light']) if isinstance(held.get('light'), list) and len(held['light']) == len(rows) else None
        for position, row in enumerate(rows):
            fields = changes.get(row.get('id'))
            if fields is not None:
                rows[position] = replaced[id(row)] = _put(dict(row), fields)
                if compact is not None:compact[position] = catalog._light_row(rows[position])
        from .catalog_runtime_delta import remember_light_snapshot
        remember_light_snapshot(catalog, held)
        # Only what the parse itself makes: whatever was derived from it since (look-ups by identifier, by AppID,
        # the titles compared…) holds the former rows and is derived again by whoever needs it.
        anew = {'key': now, 'rows': rows, 'live': [row for row in rows if not row.get('stale')], 'light': compact, 'index': None, 'providers': None,
                'by_store': {number: replaced.get(id(row), row) for number, row in (held.get('by_store') or {}).items()},
                **{name: held[name] for name in ('synced_at', 'provider_health', 'schema', 'source_model_revision') if name in held}}
    except Exception:
        catalog.drop_read_cache()
        return None
    catalog._rc = anew
    return anew


def carry(catalog, catalog_id, fields):
    """`fields` are now what readers must get for that game: `carry_many` for one game."""
    return carry_many(catalog, {str(catalog_id): fields})


def carry_many(catalog, changes, installs=False):
    """The fields of `changes` ({id: fields}) are now what readers must get for these games. Returns `'carried'` when
    the index was carried over to the catalogue file's new identity, `'moved'` when it was not — the index is then
    built again — and `'none'` when there is no catalogue file to speak of. `installs`: see `_rewrite`; the summaries
    kept for the catalogue count the installed games and are then forgotten, not carried over."""
    store = catalog.store
    with store.lock:
        path = getattr(store, 'path', None)
        try:
            before = os.stat(path)
            old = file_key(path)
        except (OSError, TypeError, ValueError):
            _forget(catalog)
            return 'none'
        was = (before.st_ino, before.st_mtime_ns, before.st_size)
        stamp = _later(catalog, path, before)
        new = f'{before.st_ino}-{stamp}-{before.st_size}'
        changed, held = None, False
        try:
            if sqlite3 is not None and callable(getattr(catalog, '_index_fresh', None)) and catalog._index_fresh() == old:
                # An index being built is left to its builder — after a short wait: the lock is shared by every catalogue
                # of the process, and a build that ends within the moment must not cost this one its index.
                held = _BUILD_LOCK.acquire(timeout=BUILD_WAIT_S)
                if held:
                    db = catalog._index_path()
                    try:changed = _rewrite(catalog, db, old, new, changes, installs)
                    except (_SQLITE_ERROR, ValueError, TypeError, OSError, KeyError):
                        changed = None
                        if left_journal(db).exists():_distrust(catalog)   # removed, built again
            try:
                os.utime(path, ns=(before.st_atime_ns, stamp))
                after = os.stat(path)
                actual, now = file_key(path), (after.st_ino, after.st_mtime_ns, after.st_size)
            except OSError:
                actual, now = old, was
            if actual == old:
                # The file keeps its identity: nothing may go on describing it but what carries the change.
                _distrust(catalog)
                catalog._indexed_light = None
                changed = None
            elif changed is not None and actual != new and not _rename(catalog._index_path(), new, actual):
                _distrust(catalog); changed = None
            if changed is not None:
                catalog._idx_key = actual
                if installs:catalog._overview_preview = catalog._updates_preview = None
                _carry_caches(catalog, old, actual, was, now, changed)
            anew = _parsed_anew(catalog, was, now, changes)
            if changed is not None:return 'carried'
            if anew is not None:
                try:catalog._schedule_index_build(anew)      # the parsed catalogue is there: its index is built from it
                except Exception:pass
            return 'moved'
        finally:
            if held:_BUILD_LOCK.release()


def _distrust(catalog):
    """The index is removed, and a journal left next to it: it is built again from the catalogue when needed."""
    catalog._invalidate_corrupt_index()
    try:left_journal(catalog._index_path()).unlink()
    except OSError:pass


def _forget(catalog):
    """Nothing kept in memory for the catalogue as it was may be served for it as it is."""
    catalog._indexed_light = None
    catalog.drop_read_cache()
