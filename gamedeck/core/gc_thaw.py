"""Bounded release of cyclic garbage captured by ``gc.freeze()``.

``defer_cyclic_gc`` freezes every tracked object when a catalogue worker ends, so the
collector never walks a large tree again. Unrelated cyclic objects alive at that moment
are frozen too and can no longer be collected once dead. One unfreeze/collect/freeze pass,
at most once per interval (three hours), only at idle and never while a worker defers collection.
"""
import gc
import time

from . import catalog_perf

# 2234.5 ms for 519 452 objects collected (PC: 150 ms). Worth it, but rarely.
THAW_INTERVAL_S = 3 * 3600.0
THAW_MIN_FROZEN = 250_000
_last_thaw = 0.0


def thaw_frozen_cycles(now=None):
    """Return the measured pass, or None when it is not due."""
    global _last_thaw
    now = time.monotonic() if now is None else now
    with catalog_perf._GC_STATE_LOCK:
        if catalog_perf._GC_DEPTH or not gc.isenabled():
            return None
        if _last_thaw and now - _last_thaw < THAW_INTERVAL_S:
            return None
        frozen = gc.get_freeze_count()
        if frozen < THAW_MIN_FROZEN:
            return None
        _last_thaw = now
        started = time.perf_counter()
        gc.unfreeze()
        collected = gc.collect()
        gc.freeze()
        return {'frozen_before': frozen, 'frozen_after': gc.get_freeze_count(), 'collected': collected,
                'ms': round((time.perf_counter() - started) * 1000, 1)}
