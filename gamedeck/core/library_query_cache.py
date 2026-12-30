"""Small identity-bound cache of returned pages, not of the whole rich catalogue."""
import copy
import json
import threading
from collections import OrderedDict
from .catalog_sqlite import MISS
from .catalog_steady import steady
from .library_query_selection import LibrarySelections, query_identity
from .library_query_index import query_indexed
from .runtime_metrics import count

MAX_PAGES = 4
MAX_BYTES = 4*1024*1024
MAX_PAGE_ROWS = 128


class LibraryPages:
    def __init__(self):
        self._lock = threading.Lock()
        self._pages = OrderedDict()
        self._bytes = 0
        self._selections = LibrarySelections()

    def _key(self, manager, args):
        return query_identity(manager, args)

    def query(self, manager, *args):
        cap = args[4]
        try: key = self._key(manager, args) if cap <= MAX_PAGE_ROWS else None
        except (OSError, ValueError, TypeError): key = None
        # Serialize scans for this manager: simultaneous identical UI requests share
        # a page and cannot each create a full-catalogue working set.
        with self._lock:
            cached = self._pages.get(key) if key is not None else None
            if cached is not None:
                count('library.page_cache_hit')
                self._pages.move_to_end(key)
                return copy.deepcopy(cached[0])
            result = steady(manager.catalog, lambda: query_indexed(manager, *args))
            if result is MISS or key is None: return result
            size = len(json.dumps(result, ensure_ascii=False, separators=(',', ':')).encode('utf-8','backslashreplace'))
            if size <= MAX_BYTES:
                while self._pages and (len(self._pages) >= MAX_PAGES or self._bytes+size > MAX_BYTES):
                    _, (_, old_size) = self._pages.popitem(last=False)
                    self._bytes -= old_size
                self._pages[key] = (copy.deepcopy(result), size)
                self._bytes += size
            return result
