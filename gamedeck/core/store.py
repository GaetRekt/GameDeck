"""Atomic, thread-safe JSON persistence.

GameDeck RPC handlers may run in worker threads (asyncio.to_thread), so every
read-modify-write goes through ``mutate`` under a per-file lock, and each save
uses a unique temporary file + fsync + atomic rename.
"""
import copy
import json
import logging
import os
import sys
import time
import threading
from pathlib import Path

from .atomic_io import atomic_open_read, atomic_read_text, atomic_write_chunks, json_chunks
from .gil_friendly import cooperative_json_loads
from .json_stream import load_json_stream
from .i18n import tr

# Catalog.json of a 450 MiB GameSourceHub source exceeds the historical 256 MiB.
# The bound only protects against a runaway file; it is not a format limit.
MAX_JSON_BYTES = 2 * 1024 * 1024 * 1024
# Above this size the file is parsed as a stream: never one giant decoded string.
STREAM_MIN_BYTES = 4 * 1024 * 1024
# Each quarantine keeps a full copy; a 500 MiB catalogue must not fill the disk.
KEEP_QUARANTINED = 2
# What says that the content itself is not JSON (JSONDecodeError and UnicodeError are ValueErrors; RecursionError: nested without end).
CONTENT_ERRORS = (ValueError, RecursionError)
LOG_EVERY_S = 60.0

_LOCKS: dict = {}
_LOCKS_GUARD = threading.Lock()


def _lock_for(path: Path) -> threading.RLock:
    key = str(Path(path).absolute())
    with _LOCKS_GUARD:
        lock = _LOCKS.get(key)
        if lock is None:
            lock = _LOCKS[key] = threading.RLock()
        return lock


def _warn(message, *args):
    try:   # Decky gives its plugins their own logger
        getattr(sys.modules.get('decky'), 'logger', logging.getLogger('GameDeck.store')).warning(message, *args)
    except Exception:
        pass


class JsonStore:
    def __init__(self, path, default, records=False):
        self.path = Path(path)
        self.default = default
        self.lock = _lock_for(self.path)
        # list-of-records stores (library, jobs, downloads, history…) drop entries
        # that are not JSON objects instead of letting one stray value break every reader.
        self.records = bool(records)
        self._records_saved = False
        self._failure_told = None
        self._last_saved_identity = None
        # Called after each write (the transfer push wakes on a write to the transfer lists, not on a clock).
        self.after_save = None

    def _default(self):
        return copy.deepcopy(self.default)

    def _quarantine(self, reason="corrupt"):
        """Move unreadable / schema-incompatible state aside before defaults are used.

        ``time_ns`` avoids collisions when more than one recovery happens in the same
        second (possible during startup when several stores are loaded together).
        """
        if not self.path.exists():
            return None
        dst = self.path.with_name(f"{self.path.name}.{reason}-{time.time_ns()}")
        try:
            os.replace(self.path, dst)
        except OSError:
            return None
        _warn('unreadable state file set aside: %s', dst.name)
        self._prune_quarantined()
        return dst

    def _prune_quarantined(self):
        prefix = self.path.name + "."
        kept = []
        for tag in ("corrupt-", "invalid-schema-", "invalid-items-"):
            try:
                rows = sorted(x for x in self.path.parent.iterdir()
                              if x.name.startswith(prefix + tag) and x.name[len(prefix + tag):].isdigit())
            except OSError:
                return
            kept += rows[-KEEP_QUARANTINED:]
            for old in rows[:-KEEP_QUARANTINED]:
                try:
                    old.unlink()
                except OSError:
                    pass
        return kept

    def _read_json(self):
        try:
            size = self.path.stat().st_size
        except OSError:
            size = 0
        if size < STREAM_MIN_BYTES:
            return cooperative_json_loads(atomic_read_text(self.path, encoding="utf-8", max_bytes=MAX_JSON_BYTES))
        # Stream the file (bounded text window, GIL yielded between elements).
        with atomic_open_read(self.path, max_bytes=MAX_JSON_BYTES) as fh:
            return load_json_stream(fh, encoding="utf-8")

    def _load_unlocked(self):
        try:
            os.stat(self.path)
        except (FileNotFoundError, NotADirectoryError):
            return self._default()
        except OSError as exc:   # A disk that does not answer is not a missing file: nothing is written over it
            self._tell_failure(exc)
            raise
        try:
            # GIL-friendly parse; streamed for large files (catalog.json).
            data = self._read_json()
        except BaseException as exc:
            # A link in the file's place is refused at every read: it is set aside too (the link, not what it leads to).
            if isinstance(exc, CONTENT_ERRORS) or isinstance(exc, OSError) and self.path.is_symlink():
                if self._quarantine("corrupt") is None and self.path.exists():
                    raise RuntimeError(tr(f'Impossible de mettre de côté le fichier d’état illisible : {self.path}', f'Cannot set aside the unreadable state file: {self.path}'))
                return self._default()
            # Unreadable is not corrupt: a user-mode reader (Steam prerequisite helper) of
            # root-owned 0600 state must never move it aside.  Neither
            # is a file above the size bound — an earlier version quarantined a valid 300 MiB catalog
            # on every read and served an empty one instead — nor one read while file descriptors or
            # memory ran out, or the disk answered with an error: the next write would then have emptied the list.
            self._tell_failure(exc)
            raise
        # A syntactically valid JSON value of the wrong root type is just as unsafe
        # to silently overwrite as malformed JSON. Preserve it for manual recovery.
        if not isinstance(data, type(self.default)):
            if self._quarantine("invalid-schema") is None and self.path.exists():
                raise RuntimeError(tr(f'Impossible de mettre de côté le fichier d’état au format inattendu : {self.path}', f'Cannot set aside the state file of an unexpected form: {self.path}'))
            return self._default()
        return self._valid_records(data)

    def _tell_failure(self, exc):
        """One line for a file that cannot be read, not one per reader: some stores are asked every few seconds."""
        now = time.monotonic()
        if self._failure_told is not None and now - self._failure_told < LOG_EVERY_S:
            return
        self._failure_told = now
        _warn('state file not read (kept as it is): %s · %s %s', self.path.name, type(exc).__name__, getattr(exc, 'errno', None) or '')

    def _valid_records(self, data):
        if not self.records or not isinstance(data, list):
            return data
        clean = [x for x in data if isinstance(x, dict)]
        if len(clean) != len(data) and not self._records_saved:
            # Keep one untouched copy for manual recovery; the cleaned list is what
            # GameDeck uses (and persists on its next write).
            self._records_saved = True
            try:
                atomic_write_chunks(self.path.with_name(f"{self.path.name}.invalid-items-{time.time_ns()}"),
                                    json_chunks(data, ensure_ascii=False), 0o600)
                self._prune_quarantined()
            except Exception:
                pass
        return clean

    def load(self):
        with self.lock:
            return self._load_unlocked()

    def _save_unlocked(self, data):
        # Compact UTF-8: catalog/history/jobs are rewritten often. indent=2 roughly
        # doubled the write+fsync cost on a 10k-row catalogue.  Use the shared
        # GameDeck-internal atomic primitive so root-owned settings get the same
        # no-follow + directory-fsync guarantees as metadata/tokens.
        # Streamed (iterencode) instead of one json.dumps call — see
        # atomic_write_chunks: a single 10-20 MB dumps starved Decky's event loop.
        # Same chunked writes, encoded by the C accelerator (json_chunks).
        self._last_saved_identity = None
        self._last_saved_identity = atomic_write_chunks(self.path, json_chunks(data, ensure_ascii=False, separators=(",", ":")), 0o600)
        hook = getattr(self, 'after_save', None)
        if hook is not None:
            try:
                hook()
            except Exception:
                pass

    def save(self, data):
        with self.lock:
            self._save_unlocked(data)

    def mutate(self, fn):
        """Atomically load, let ``fn`` modify the data in place (or return a
        replacement), save it, and return what ``fn`` returned."""
        with self.lock:
            data = self._load_unlocked()
            result = fn(data)
            self._save_unlocked(data if result is None or result is data else result)
            return result
