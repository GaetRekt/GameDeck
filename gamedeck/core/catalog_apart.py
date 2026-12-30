"""What needs the whole catalogue in memory is done in another process.

A catalogue of 52 000 games is 352 MB of JSON and 1.2 GB once parsed, and a service that parsed it once keeps most of
that for hours, games included. The service reads the index (`catalog_sqlite`); what the index cannot answer — it is
missing, or the catalogue file itself must be written — is asked of a process that ends when it is done
(`catalog_sync_child`), as the synchronisation is.

A small catalogue costs less to parse than an interpreter to start: under `APART_BYTES` all is done here, as before.
So it is when no other process can be started; the diagnostic counts those complete readings and says who asked.
"""
import asyncio
import functools
import inspect
import os
import threading
import time
from pathlib import Path

from .runtime_metrics import count, span

APART_BYTES = 16 * 1024 * 1024
RETRY_S = 120.0      # an index that could not be made is not asked for again before this


class Apart:
    def __init__(self, app):
        self.app, self._flight, self._not_before = app, threading.Lock(), 0.0
        if (catalog := getattr(app, 'catalog', None)) is None:return      # doubles of the plugin's own tests
        catalog._apart = self
        try:
            from .catalog_publication import sweep
            from .secure_fetch_dirs import remove_left_folders
            sweep(app.catalog.store.path); remove_left_folders(Path(app.runtime_dir) / 'catalog-cache')
        except Exception:pass

    def stopping(self):return bool(getattr(self.app, '_catalog_children_stopped', False))

    def wanted(self):
        """Whether the catalogue is large enough, and another process may do the work."""
        if not getattr(self.app, 'catalog_sync_in_child', False) or self.stopping():return False
        try:return os.stat(self.app.catalog.store.path).st_size >= APART_BYTES
        except (OSError, TypeError):return False

    def _run(self, order, **how):
        from .catalog_sync_child import run_order
        with span('catalog.apart.' + order['do']):return run_order(self.app, order, **how)

    def index(self):
        """The key of an index of the catalogue as it is, made if need be; None when it could not be."""
        catalog = self.app.catalog
        if not self.wanted():return None
        try:asyncio.get_running_loop()
        except RuntimeError:pass
        else:                                  # never on the event loop: the next question finds it
            self.prepare()
            return None
        # A catalogue being replaced is seen between two renames: its writer holds this lock.
        if catalog.store.lock.acquire(timeout=5):
            try:key = catalog._index_current()
            finally:catalog.store.lock.release()
            if key:return key
        with self._flight:
            key = catalog._index_current()
            if key or time.monotonic() < self._not_before:return key
            try:self._run({'do': 'index'})
            except Exception as exc:
                self._not_before = time.monotonic() + RETRY_S
                self._say(exc)
                return None
            key = catalog._index_current()
            if not key:self._not_before = time.monotonic() + RETRY_S
            return key

    def prepare(self):
        """Have the index made, without waiting for it."""
        if self._flight.locked() or time.monotonic() < self._not_before:return
        threading.Thread(target=self.index, name='gamedeck-catalog-index-apart', daemon=True).start()

    def write(self, name, args, kwargs, here, touched=None, **how):
        """`catalog.<name>(*args)`, which writes the catalogue, done apart — or `here()` when it cannot be."""
        from .catalog_sync_child import Unavailable
        if not self.wanted():return here()
        try:return self._run({'do': 'write', 'name': name, 'args': list(args), 'kwargs': dict(kwargs), 'touched': touched}, **how)
        except Unavailable as exc:
            self._say(exc)
            return here()

    def _say(self, exc):
        count('catalog.apart.unavailable')
        try:
            from .redaction import redact_text
            self.app.logs.add('warning', f'catalogue: other process unavailable ({redact_text(exc)})')
        except Exception:pass


def apart(touched=None, progress=''):
    """Above a method that writes the whole catalogue. `touched(*args)`: the games it can change, None when that is
    not known. `progress`: the parameter that takes a function told of the advance."""
    def decorate(fn):
        @functools.wraps(fn)
        def wrapper(self, *args, **kwargs):
            host = getattr(self, '_apart', None)
            if host is None:return fn(self, *args, **kwargs)
            here = lambda: fn(self, *args, **kwargs)
            if progress:
                given = dict(inspect.signature(fn).bind(self, *args, **kwargs).arguments)
                given.pop('self', None)
                told = given.pop(progress, None)
                return host.write(fn.__name__, [], given, here, None, **({'progress': lambda patch: told(**patch)} if told else {}))
            try:ids = None if touched is None else sorted({str(cid) for cid in touched(*args, **kwargs)})
            except Exception:ids = None
            return host.write(fn.__name__, args, kwargs, here, ids)
        return wrapper
    return decorate
