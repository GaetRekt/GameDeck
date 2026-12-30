"""The catalogue file and its index, written together by a process of their own.

The backend read the whole catalogue again after every synchronisation: the process that synchronises replaced
`catalog.json` and ended before the index of the new file was built, so the first reader found no index and parsed
352 MB (6.6 s, 1.2 GB that the backend then kept for the length of a game). Here the new file and its index are
prepared beside the ones in use, and put in their place in one go:

1. under the backend's catalogue lock, the document is computed from the file as it is and from the library;
2. without the lock, the new file is written under another name and its index is built from the document;
3. under the lock again, the two are renamed. A rename keeps what names a file (its number, date and size), so the
   index prepared for the one is the index of the other.

Between 1 and 3 the backend goes on serving the former catalogue with its index. If the catalogue changed meanwhile:
a new date alone means what is kept beside it changed for some game (a session, an installation) — the index is made
again from the same document; another file means another writer — the work is done again from that file.

What the document says of the library (`library.json` belongs to the backend) is not written here: those changes are
handed to the backend, which makes them in the same locked moment.
"""
import os
from pathlib import Path

from . import catalog_found, catalog_sessions
from .atomic_io import atomic_write_chunks, json_chunks
from .catalog_common import _jcopy

PATIENCE = 2      # times the work is done again without holding the lock; after that the lock is kept to the end


def beside(path, name):
    return path.with_name(path.name + name)


def sweep(path):
    """Remove what a process that was stopped had prepared. A live one's is left alone."""
    from .catalog_sqlite import _pid_alive
    for old in path.parent.glob(path.name + '.next-*'):
        try:owner = int(old.name[len(path.name) + 6:].split('.', 1)[0])
        except ValueError:continue
        if owner != os.getpid() and _pid_alive(owner):continue
        try:old.unlink()
        except OSError:pass


class LibraryAside:
    """The library as it will be: what the document's writer changes of it is kept here and handed over, not written."""
    CHANGES = ('merge', 'add', 'remove', 'update', 'remap_catalog_ids')

    class _Store:
        def __init__(self, store):
            self.path, self.lock, self._real, self.rows = store.path, store.lock, store, None

        def _load_unlocked(self):return _jcopy(self.rows if self.rows is not None else self._real.load())
        load = _load_unlocked

        def _save_unlocked(self, rows):self.rows = _jcopy(rows)
        save = _save_unlocked

        def mutate(self, fn):
            rows = self._load_unlocked()
            done = fn(rows)
            self.rows = rows if done is None or done is rows else done
            return done

    def __init__(self, library):
        from .library import Library
        self._library = Library(library.store.path, library.home)
        self._library.store = self._Store(library.store)
        self.changes = []

    def refresh(self):
        """Read again from the file, with the changes kept so far."""
        self._library.store.rows = None
        for name, args in self.changes:getattr(self._library, name)(*args)

    def __getattr__(self, name):
        method = getattr(self._library, name)
        if name not in self.CHANGES:return method

        def changed(*args):
            self.changes.append((name, _jcopy(list(args))))
            return method(*args)
        return changed


class Publication:
    """`lock()` returns once the backend holds the catalogue lock; `unlock(**told)` tells it to let go."""

    def __init__(self, catalog, lock, unlock):
        self.catalog, self._lock, self._unlock = catalog, lock, unlock
        self.path = Path(catalog.store.path)
        self.next = beside(self.path, f'.next-{os.getpid()}')
        self.document, self.expected, self.held_file, self.base = None, None, None, None
        sweep(self.path)
        catalog.library = self.library = LibraryAside(catalog.library)
        catalog.store.save = self._keep                       # what a writer saves is kept, and published below
        catalog._schedule_index_build = lambda _cache: None    # built here, before the file is in place

    def _keep(self, document):self.document = document

    def _identity(self):
        try:st = os.stat(self.path)
        except OSError:return None
        return st.st_ino, st.st_size, st.st_mtime_ns

    def _look(self):
        """Note the catalogue the work starts from. Its file is kept open: its number is not given to another."""
        self._let_go()
        try:self.held_file = os.open(self.path, os.O_RDONLY)
        except OSError:self.held_file = None
        self.expected = self._identity()

    def _let_go(self):
        if self.held_file is not None:os.close(self.held_file)
        self.held_file = None

    def _beside_again(self):
        """What is kept beside the catalogue, read again from the disk; what this work forgets of it stays forgotten."""
        found = catalog_found._state(self.catalog)
        with found['lock']:
            forgotten = list(found.get('aside') or [])
            found['games'], found['aside'] = None, []
        sessions = catalog_sessions._state(self.catalog)
        with sessions['lock']:sessions['games'] = None
        for ids, names in forgotten:catalog_found.forget(self.catalog, ids, names)
        self.library.refresh()

    def carry_out(self, work):
        """`work(first)` changes the catalogue as it does in the backend; its answer is returned once the catalogue it
        saved is in place. It is called again, with `first` false, when another writer replaced the file meanwhile."""
        for attempt in range(PATIENCE + 1):
            keep = attempt == PATIENCE
            self._lock()
            locked = True
            try:
                self._look()
                self.document, self.library.changes = None, []
                found = catalog_found._state(self.catalog)
                with found['lock']:found['aside'] = []
                self._beside_again()
                self.base = self.catalog._index_current()
                answer = _jcopy(work(attempt == 0))              # the rows it may hold are completed for the index
                if self.document is None:                       # nothing to write in the catalogue
                    self._unlock(library=self.library.changes); locked = False
                    return answer
                if not keep:self._unlock(); locked = False
                self._write()
                self._index(getattr(self.catalog, '_touched', None))
                for again in range(PATIENCE + 1):
                    if not locked:self._lock(publish=True); locked = True
                    now = self._identity()
                    if now == self.expected:
                        self._publish()
                        self._unlock(published=True, library=self.library.changes); locked = False
                        return answer
                    if (now or ())[:2] != (self.expected or ())[:2]:break     # another file: from the start
                    self.expected = now
                    if again < PATIENCE - 1:self._unlock(); locked = False
                    self._beside_again()
                    self._index(None)
            finally:
                if locked:self._unlock()
                self._let_go()
                self._remove_next()
        raise RuntimeError('The catalogue kept changing')

    def _write(self):
        """The new file, under its other name; and the rows whose values kept beside the catalogue it may now hold."""
        waiting = set()
        for module in (catalog_found, catalog_sessions):
            state = module._state(self.catalog)
            with state['lock']:waiting |= set(module._games(state))
        self.settled = {'games': [_jcopy(row) for row in self.document.get('games') or [] if isinstance(row, dict) and row.get('id') in waiting]}
        self.named = atomic_write_chunks(self.next, json_chunks(self.document, ensure_ascii=False, separators=(',', ':')), 0o600)

    def _index(self, touched):
        """The index of the new file, under its other name. The parsed form a reader would build is what it is made of."""
        catalog, store = self.catalog, self.catalog.store
        base = self.base if touched is not None else None
        home = catalog._index_path(), beside(self.path, '.browse.sqlite')
        store.path = self.next
        catalog._idx_key = catalog._gd_browse_key = None
        try:
            cache = catalog._build_read_cache(self.named, doc=self.document)
            catalog._rc = None
            key = '-'.join(str(x) for x in self.named)
            from .catalog_index_derive import derive
            if not (base and derive(catalog, key, cache, home, base, touched)):catalog._build_index_now(key, cache)
        finally:
            store.path = self.path
            catalog._rc = None
            catalog._idx_key = catalog._gd_browse_key = None

    def _publish(self):
        """Caller holds the lock. The index first: until the file follows, it only looks like one that is not there."""
        from .catalog_sqlite import _drop_left_journal
        for name in ('.index.sqlite', '.browse.sqlite'):
            ready, used = beside(self.next, name), beside(self.path, name)
            if ready.is_file():
                os.replace(ready, used)
                _drop_left_journal(used)
        os.replace(self.next, self.path)
        fd = os.open(self.path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
        # Now the file holds them: what it holds is no longer kept beside it, and what the work forgot is forgotten.
        found, sessions = catalog_found._state(self.catalog), catalog_sessions._state(self.catalog)
        with found['lock']:
            forgotten = list(found.get('aside') or [])
            found['games'] = found['aside'] = None
        with sessions['lock']:sessions['games'] = None
        for ids, names in forgotten:catalog_found.forget(self.catalog, ids, names)
        for module in (catalog_sessions, catalog_found):
            try:module.settle(self.catalog, self.settled)
            except Exception:pass
        self.catalog._updates_preview = self.catalog._overview_preview = None
        self.document = None

    def _remove_next(self):
        for old in self.path.parent.glob(self.next.name + '*'):
            try:old.unlink()
            except OSError:pass
