"""Bounded immutable ordinals for page turns; no rich catalogue rows retained."""
import hashlib
import json
import sys
from collections import OrderedDict
from .catalog_sqlite import file_key
from .runtime_metrics import count

MAX_SELECTIONS = 2
MAX_SELECTION_BYTES = 2 * 1024 * 1024
MAX_SELECTION_ROWS = 50000


def query_identity(manager, args):
    identities = []
    for owner in (manager.catalog, manager.library, manager):
        path = getattr(getattr(owner, 'store', None), 'path', None)
        if path is None: return None
        try: identities.append(file_key(path))
        except FileNotFoundError: identities.append(None)
    encoded = json.dumps(args, sort_keys=True, separators=(',', ':')).encode()
    return (*identities, hashlib.sha256(encoded).digest())


class LibrarySelections:
    # All access is serialized by the owning LibraryPages._lock, including scans.
    def __init__(self):
        self._entries = OrderedDict()
        self._bytes = 0

    def identity(self, manager, args):
        try: return query_identity(manager, args)
        except (OSError, ValueError, TypeError): return None

    def get(self, key):
        item = self._entries.get(key) if key is not None else None
        if item is None: return None
        self._entries.move_to_end(key)
        count('library.selection_cache_hit')
        return item[0]

    def put(self, key, ordinals, categories):
        if key is None or len(ordinals) > MAX_SELECTION_ROWS: return
        plan = (tuple(ordinals), tuple(categories))
        size = sys.getsizeof(plan) + sum(sys.getsizeof(x) + sum(map(sys.getsizeof, x)) for x in plan)
        size += sys.getsizeof(key) + sum(map(sys.getsizeof, key)) + 512  # conservative map/entry overhead
        if size > MAX_SELECTION_BYTES: return
        self.discard(key)
        while self._entries and (len(self._entries) >= MAX_SELECTIONS or self._bytes + size > MAX_SELECTION_BYTES):
            _, (_, previous) = self._entries.popitem(last=False)
            self._bytes -= previous
        self._entries[key] = (plan, size)
        self._bytes += size
        count('library.selection_cache_store')

    def discard(self, key):
        previous = self._entries.pop(key, None)
        if previous is not None: self._bytes -= previous[1]

    def clear(self):
        self._entries.clear()
        self._bytes = 0
