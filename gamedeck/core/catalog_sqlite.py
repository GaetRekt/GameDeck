"""SQLite index of catalog.json for the hot read paths + idle release of the parse.

Formerly the whole parsed catalogue (16k+ games, 100+ MiB of JSON → several hundred
MiB of Python objects) stayed resident for the life of the backend, with a light copy and
a search index on top; on large GameSourceHub/Hydra catalogues the backend was OOM-killed. catalog.json stays the single source of truth — sync, merge and every write
are unchanged. After each change a background thread writes ``catalog.json.index.sqlite``
(one JSON row per game + id / Store AppID / shortcut AppID maps + counters). The frequent
lookups (game page, store page, Downloads feed, status) read that index; the full parse
is only rebuilt for heavy operations (sync, cleanup, full-text match) and is released
after ``IDLE_RELEASE_S`` seconds without such use.
"""
from .runtime_metrics import observed
from .textsafe import dumps as _dumps
import gc
import json
import os
try:  # Decky runs plugins with its own embedded Python: sqlite3 may not be bundled.
    import sqlite3
    _SQLITE_ERROR = sqlite3.Error
except ImportError:  # pragma: no cover - exercised by a test with a blocked import
    sqlite3 = None
    _SQLITE_ERROR = OSError
import threading
import time
from contextlib import closing

MISS = object()
_BUILD_LOCK = threading.Lock()
BUILD_SETTLE_S = 3.0
IDLE_RELEASE_S = 90.0
TRIM_AGAIN_S = 60.0
# v3 recomputes source-pinned update state; old derived rows must not advertise another repack.
INDEX_SCHEMA = '3'


def file_key(path):
    st = os.stat(path)
    return f'{st.st_ino}-{st.st_mtime_ns}-{st.st_size}'


def _drop_left_journal(db):
    """A row of the index can be rewritten in place (catalog_index_patch), under SQLite's rollback journal. A
    journal a power cut left behind belongs to the index it was written for, never to one built or removed since."""
    try:
        db.with_name(db.name + '-journal').unlink(missing_ok=True)
    except OSError:
        pass


def _pid_alive(pid):
    try:
        os.kill(int(pid), 0)
    except ProcessLookupError:
        return False
    except (PermissionError, OSError):
        return True
    return True


class CatalogSqliteIndexMixin:
    def _index_path(self):
        p = self.store.path
        return p.with_name(p.name + '.index.sqlite')

    def _index_connect(self):
        # SQLite file: URIs must percent-encode #, ? and % in profile paths.
        # A raw path silently points at a different database or raises 'unable to open'.
        uri = self._index_path().absolute().as_uri() + '?mode=ro'
        return closing(sqlite3.connect(uri, uri=True, timeout=2, check_same_thread=False))

    def _index_fresh(self):
        """The key of the index of the catalogue as it is, else None. The service of a large catalogue has it made by
        another process when it is missing, and waits for it, rather than read the catalogue itself (`catalog_apart`)."""
        key = self._index_current()
        host = getattr(self, '_apart', None)
        return key if key or host is None else host.index()

    def _index_current(self):
        """Current catalog.json key when the index describes exactly that file, else None."""
        store = getattr(self, 'store', None)
        if sqlite3 is None or store is None or not getattr(store, 'path', None):
            return None                                   # doubles / in-memory catalogues
        try:
            key = file_key(store.path)
        except (OSError, TypeError):
            return None
        # The index can be removed by disk cleanup while Decky remains running.
        # Never advertise an in-memory key for a missing SQLite file; doing so
        # leaves the alternative catalogue stuck with a permanent SQL error.
        if getattr(self, '_idx_key', None) == key:
            if self._index_path().is_file():
                return key
            self._idx_key = None
            return None
        if not self._index_path().is_file():
            return None
        try:
            with self._index_connect() as con:
                meta = dict(con.execute('select key, value from meta').fetchall())
                found = meta.get('file_key') == key and meta.get('schema') == INDEX_SCHEMA
                if found:
                    # An index found on disk must also give what is kept beside the catalogue for a game
                    # (catalog_sessions). One written before the plugin stopped between the two is built again.
                    from .catalog_sessions import index_holds
                    from .catalog_found import index_gives      # Likewise for what sheets found
                    found = index_holds(self, con) and index_gives(self, con)
        except _SQLITE_ERROR:
            return None
        if found:
            self._idx_key = key
            return key
        return None

    def _invalidate_corrupt_index(self):
        # catalog.json, not SQLite, is authoritative. Do not quarantine the games
        # or keep serving a broken cache after a partial disk/write failure.
        self._idx_key = None
        try:
            self._index_path().unlink(missing_ok=True)
        except OSError:
            pass
        _drop_left_journal(self._index_path())

    def _index_one(self, sql, args):
        if not self._index_fresh():
            return MISS
        try:
            with self._index_connect() as con:
                row = con.execute(sql, args).fetchone()
            result = json.loads(row[0]) if row else None
            if result is not None and not isinstance(result, dict):raise ValueError('Not a game')  # Was served as it was
        except (UnicodeEncodeError, OverflowError):   # an id with half a character, a number past 64 bits: in no index, and no sign of a corrupt one
            return MISS
        except ValueError:
            self._invalidate_corrupt_index()
            return MISS
        except _SQLITE_ERROR:
            return MISS
        self.release_idle_cache()
        return result

    # ---- hot lookups (MISS → caller falls back to the parsed cache) -----------------
    def index_get(self, catalog_id):
        return self._index_one('select json from games where id=? order by ord limit 1', (str(catalog_id),))

    def index_get_many(self, ids):
        if not self._index_fresh():
            return MISS
        out = {}
        try:
            with self._index_connect() as con:
                for cid in ids:
                    row = con.execute('select json from games where id=? order by ord limit 1', (cid,)).fetchone()
                    if row:
                        out[cid] = json.loads(row[0])
                        if not isinstance(out[cid], dict):raise ValueError('Not a game')
        except (UnicodeEncodeError, OverflowError):   # as in _index_one: the batch is read from the cache, the index stays
            return MISS
        except ValueError:
            self._invalidate_corrupt_index()
            return MISS
        except _SQLITE_ERROR:
            return MISS
        return out

    def index_by_store(self, n):
        return self._index_one('select g.json from store_map s join games g on g.ord=s.ord where s.store_appid=?', (int(n),))

    def index_by_appid(self, variants):
        if not self._index_fresh():
            return MISS
        for v in variants:
            row = self._index_one('select g.json from appid_map a join games g on g.ord=a.ord where a.variant=?', (int(v),))
            if row is MISS or row is not None:
                return row
        return None

    def index_info(self):
        if not self._index_fresh():
            return MISS
        try:
            with self._index_connect() as con:
                meta = dict(con.execute('select key, value from meta').fetchall())
            return json.loads(meta['info'])
        except (_SQLITE_ERROR, KeyError, ValueError):
            return MISS

    # ---- build / release -------------------------------------------------------------
    def _schedule_index_build(self, c):
        key = '-'.join(str(x) for x in (c.get('key') or ())) if c.get('key') else ''
        if sqlite3 is None or not key or getattr(self, '_idx_key', None) == key or getattr(self, '_idx_building', None) == key:
            return
        self._idx_building = key
        # The cache travels in a box so the thread object never keeps the last
        # reference (its teardown would free a 100k-game parse in one GIL-long cascade).
        from .catalog_index_wait import register
        threading.Thread(target=self._build_index, args=(key, [c], register(self)), name='gamedeck-catalog-index', daemon=True).start()

    def _build_index(self, key, box, waiter=None):
        # A sync rewrites catalog.json in bursts: wait until the file settles, build one
        # index at a time, and give up as soon as the file moved on (a newer build follows).
        box = box if isinstance(box, list) else [box]   # direct callers may pass the cache
        from .catalog_index_wait import register, settled, finish
        waiter=waiter or register(self)
        try:
            if not settled(self,key,BUILD_SETTLE_S,waiter):return
            while not _BUILD_LOCK.acquire(timeout=.05):
                if not settled(self,key,0,waiter):return
            try:
                if settled(self,key,0,waiter):self._build_index_now(key, box[0])
            finally:_BUILD_LOCK.release()
        finally:
            _release_cache_box(box)
            finish(self,waiter)
            if getattr(self, '_idx_building', None) == key:
                self._idx_building = None

    def _index_answers(self, c):
        """What follows from a pass over every game: who answers for each Store AppID and each Steam AppID — as
        (number, ordinal) — and the summary."""
        rows = c['rows']
        ord_of = {id(x): i for i, x in enumerate(rows)}
        appid = {}
        for x in rows:
            try:
                aid = int(x.get('steam_appid') or 0)
            except (TypeError, ValueError):
                aid = 0
            for v in (self._appid_variants(aid) if aid else ()):
                cur = appid.get(v)
                if cur is None or self._appid_row_rank(x) > self._appid_row_rank(cur):
                    appid[v] = x
        from .catalog_state_index import COUNTED, row_counts   # One definition, for the build and for a change in place
        totals = [0] * len(COUNTED)
        for g in rows:
            for position, one in enumerate(row_counts(g)):totals[position] += one
        info = {'schema': c.get('schema'), 'source_model_revision': int(c.get('source_model_revision') or 0),
                'synced_at': c.get('synced_at', 0), 'providers': c.get('provider_health', {}), 'count': len(rows), **dict(zip(COUNTED, totals))}
        return ([(int(n), ord_of[id(x)]) for n, x in (c.get('by_store') or {}).items() if id(x) in ord_of],
                [(int(v), ord_of[id(x)]) for v, x in appid.items() if id(x) in ord_of], info)

    @observed('catalog.index_build')
    def _build_index_now(self, key, c):
        db = self._index_path()
        # A build interrupted by a crash/reload leaves a catalogue-sized temp file.
        # Do not delete another *live* Decky process' temp during a reload overlap;
        # stale files from dead/reused PIDs (including our own old thread ids) are safe.
        for old in db.parent.glob(db.name + '.*.tmp'):
            tail=old.name[len(db.name)+1:]
            try:owner=int(tail.split('.',1)[0])
            except (TypeError,ValueError):owner=0
            if owner and owner != os.getpid() and _pid_alive(owner):continue
            try:old.unlink()
            except OSError:pass
        tmp = db.with_name(f'{db.name}.{os.getpid()}.{threading.get_ident()}.tmp')
        try:
            rows = c['rows']
            stores, appids, info = self._index_answers(c)
            tmp.unlink(missing_ok=True)
            with closing(sqlite3.connect(str(tmp))) as con:
                con.executescript('pragma journal_mode=off; pragma synchronous=off;'
                                  'create table meta(key text primary key, value text);'
                                  'create table games(ord integer primary key, id text, json text);'
                                  'create table store_map(store_appid integer primary key, ord integer);'
                                  'create table appid_map(variant integer primary key, ord integer);')
                con.executemany('insert into games values(?,?,?)', ((i, str(x.get('id') or ''), _dumps(x)) for i, x in enumerate(rows)))
                con.execute('create index games_id on games(id, ord)')
                con.executemany('insert into store_map values(?,?)', stores)
                con.executemany('insert into appid_map values(?,?)', appids)
                con.executemany('insert into meta values(?,?)', [('schema', INDEX_SCHEMA), ('file_key', key), ('info', _dumps(info)), ('built_at', str(int(time.time())))])
                try:  # the compact rows are an addition: without them the index is the one it always was
                    from .catalog_light_index import write_light
                    write_light(self, con, rows)
                except Exception:
                    con.execute('drop table if exists light');con.execute("delete from meta where key='light'")
                try:  # and the titles the search compares, so that a search does not parse the whole catalogue
                    from .catalog_title_index import write_titles
                    write_titles(con, rows)
                except Exception:
                    con.execute('drop table if exists titles');con.execute("delete from meta where key='titles'")
                try:  # and what the start-up reconciliation compares with the library
                    from .catalog_presence_index import write_presence
                    write_presence(self, con, rows)
                except Exception:
                    con.execute('drop table if exists presence');con.execute('drop table if exists refs');con.execute("delete from meta where key='presence'")
                try:  # and the identifiers two games share: a game that has one is not changed in place (catalog_state_index)
                    from .catalog_state_index import write_ties
                    write_ties(self, con, rows)
                except Exception:
                    con.execute('drop table if exists ties');con.execute("delete from meta where key='ties'")
                con.commit()
            os.chmod(tmp, 0o600)
            os.replace(tmp, db)
            from .atomic_io import take_folder_owner
            take_folder_owner(db)   # The Decky user's settings folder, his file (root:root after a build by root)
            _drop_left_journal(db)
            if file_key(self.store.path) == key:
                self._idx_key = key
                try:  # the Store's filter table, from the same games: nothing reads them all again to build it
                    from .catalog_browse import build_browse_with_index
                    build_browse_with_index(self, key, rows)
                except Exception:
                    pass
        except Exception as exc:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
            try:
                self.logs.add('warning', f'index catalogue SQLite : {exc}')
            except Exception:
                pass
        finally:
            if getattr(self, '_idx_building', None) == key:
                self._idx_building = None

    @observed('catalog.idle_release')
    def release_idle_cache(self, idle=None):
        """Drop the full parse once the index covers this exact file and nobody used it lately."""
        from .catalog_title_index import release_idle_titles
        release_idle_titles(self, idle)
        self._trim_once_more()
        c = getattr(self, '_rc', None)
        idle = IDLE_RELEASE_S if idle is None else max(0.0, float(idle))
        last_used = float(getattr(self, '_rc_used_at', 0) or 0)
        # ``0`` means "no active user recorded".  Treating it as a real monotonic
        # timestamp made release depend on host uptime: on a freshly booted Deck the
        # cache could not be freed for the first 90 seconds, and the regression test
        # itself was non-deterministic for exactly the same reason.
        if not c or (last_used > 0 and time.monotonic() - last_used < idle):
            return False
        key = '-'.join(str(x) for x in (c.get('key') or ())) if c.get('key') else ''
        if not key or getattr(self, '_idx_key', None) != key:
            return False
        c = None  # Release our inspection reference before deallocation and heap trimming.
        self.drop_read_cache()
        # No gc.unfreeze() + full collection any more.  Provider snapshots (100k+
        # rows) stay resident and frozen; unfreezing made this pass walk all of them again
        # (150-500 ms of GIL on every idle release).  Catalogue trees are acyclic and freed
        # by reference counting; only the young generations are collected here.
        gc.collect(1)
        from .gc_thaw import thaw_frozen_cycles
        thawed = thaw_frozen_cycles()  # Bounded (gc_thaw.THAW_INTERVAL_S); cycles frozen with the trees were never freed
        if thawed:
            try:
                self.logs.add('info', f"gc thaw: {thawed['collected']} collected, {thawed['frozen_before']}->{thawed['frozen_after']} frozen, {thawed['ms']} ms")
            except Exception:
                pass
        self._forget_compact()   # Read while the parse was there, they would keep its memory from going back
        from .memory_trim import trim_process_memory
        trim_process_memory()
        self._trim_again_at = time.monotonic() + TRIM_AGAIN_S
        return True

    def _trim_once_more(self):
        """A minute after the parse was let go: what was still borrowed at the first trim has been given back since,
        and the journal says what is left. Up to 1.26 GB stayed on a console, and nothing told it."""
        due = getattr(self, '_trim_again_at', None)
        if due is None or time.monotonic() < due:return
        self._trim_again_at = None
        from .memory_trim import trim_process_memory
        from .runtime_metrics import _memory_kib
        before = _memory_kib()
        if not trim_process_memory(0):return
        after = _memory_kib()
        try:
            if before and after:self.logs.add('info', f"catalogue parse released: {before['VmRSS'] // 1024} MB held a minute later, {after['VmRSS'] // 1024} MB after a second trim")
        except Exception:pass

    def _forget_compact(self):
        """Let go of the compact rows kept for the interface (`_indexed_light`), keeping their prints so that the next
        change is still sent as the rows that changed. They are read again from the index — 0.3 s for 15 940 games on
        a console — the next time they are asked for, in memory that is then compact."""
        saved = getattr(self, '_indexed_light', None)
        if not saved:return
        from .catalog_runtime_delta import remember_light_snapshot
        remember_light_snapshot(self, {'key': saved['key'], 'light': saved['rows']})
        self._indexed_light = None

    def drop_read_cache(self):
        """Forget the parsed catalogue, freeing it in slices (never one GIL-long cascade).

        Readers (RPC threads, the SQLite index builder) may still iterate the cache they
        obtained: its containers are never mutated.  References to the big lists are
        copied, the cache object is dropped (cheap: its rows survive in the copies), then
        the copies are released in slices.  A reader still holding the cache simply
        keeps it alive until it is done.
        """
        box = [getattr(self, '_rc', None)]
        self._rc = None
        _release_cache_box(box)


def _release_cache_box(box):
    """Drop the parsed-catalogue cache held in ``box`` without mutating it.

    References to its big lists are copied first; when ``box`` held the last reference,
    the cache dies cheaply (its rows survive in the copies) and the copies are then freed
    in slices.  When a reader still holds the cache, it simply stays alive.
    """
    c = box.pop() if box else None
    if not isinstance(c, dict):
        return
    keep = [list(c[k]) for k in ('rows', 'light') if isinstance(c.get(k), list)]
    if isinstance(c.get('index'), dict):
        keep.append(list(c['index'].values()))
    c = None
    from .gil_friendly import release_owned
    release_owned(*keep)
