"""Small caches that keep the memory of a synchronisation from coming back.

Python's own allocator gives an arena back to the system only when nothing is left in it. A synchronisation
allocates hundreds of megabytes of rows — and, among them, the entries of the small caches it fills on the way: the
titles it compares, 16 384 at a time. The rows die; one cache entry left in a pool keeps its whole arena. Measured
on the main source of a console (51 194 rows): 1 034 MB after the refresh, 619 MB once the rows were given
back, and 402 MB once four title caches were emptied — they held 65 000 entries spread over 9 000 pools.

Such a cache is marked `@forgettable`; `forget_all` empties them, and is called each time the heap is trimmed
after something large was released (`memory_trim`). They fill again as they are used, in memory that is compact.

The same holds for what a long-lived object keeps between two requests of the interface — the compact rows of
the catalogue (`CatalogService._forget_compact`): 15 940 small rows read while a synchronisation's memory was still
there kept 330 to 400 MB of it from coming back. Such an object gives a method with `forget_with`.
"""
import weakref

_CLEAR = []
_OWNERS = []


def forgettable(cached):
    """Above `@lru_cache`: this cache is emptied before the heap is trimmed."""
    _CLEAR.append(cached.cache_clear)
    return cached


def forget_with(method):
    """A bound method to call before the heap is trimmed, for as long as its object lives (kept weakly)."""
    _OWNERS.append(weakref.WeakMethod(method))


def forget_all():
    for clear in list(_CLEAR):
        try:clear()
        except Exception:pass
    alive = []
    for ref in list(_OWNERS):
        method = ref()
        if method is None:continue
        alive.append(ref)
        try:method()
        except Exception:pass
    _OWNERS[:] = alive
    return len(_CLEAR)
