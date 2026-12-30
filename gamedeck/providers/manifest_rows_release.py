"""A source gives back the rows of its feed when nobody uses them.

A synchronisation loads every row of a source, and nothing let go of them afterwards: on a console the
backend stayed at 1.5 GB after a source refresh (51 194 rows, 1.7 GB at the peak) until the plugin restarted —
through whatever game was played meanwhile. The rows are 400 to 500 MB of it; the rest is
the catalogue's own memory (see ``core.memory_forget``). Installing a game has not needed these rows,
and a search of the catalogue reads the catalogue's own index.

After `ROWS_IDLE_RELEASE` without a refresh, a synchronisation borrowing them or a search, the source is left as
it is after a start: whoever needs the rows loads them again. What that costs: the next synchronisation downloads
the feed whole instead of asking whether it changed (80 s instead of 8).
"""
import time

from ..core.gil_friendly import release_owned
from ..core.memory_trim import trim_process_memory

ROWS_IDLE_RELEASE = 600.0   # s without use
ROWS_WORTH = 5000           # under this many rows a source keeps them: loading them again costs more than they weigh


def release_idle_rows(provider, now=None):
    """Called by the idle pump, off the event loop. True when the rows were given back. A list someone borrowed
    is never emptied: only this source's own references go, and the rows die slice by slice."""
    task = getattr(provider, '_search_refresh_task', None)
    if task is not None and not task.done():return False
    now = time.time() if now is None else float(now)
    with provider._row_cache_lock:
        rows = provider._normalized_rows
        if not isinstance(rows, list) or len(rows) < ROWS_WORTH:return False
        if now - max(float(provider._fetched or 0), float(getattr(provider, '_rows_used_at', 0) or 0)) < ROWS_IDLE_RELEASE:return False
        by_id, cache = getattr(provider, '_index_rows_by_id', None), provider._row_cache
        provider._normalized_rows = None;provider._row_cache = None;provider._schema = None;provider._last_refresh_not_modified = False
        if isinstance(by_id, dict):provider._index_rows_by_id = {}
    mine = [list(rows)];rows = None
    if isinstance(cache, tuple) and len(cache) == 2 and isinstance(cache[1], list):mine.append(list(cache[1]))
    if isinstance(by_id, dict):mine.append(by_id)
    release_owned(*mine);trim_process_memory(0)       # now: another source given back a moment ago must not keep this one waiting
    return True
