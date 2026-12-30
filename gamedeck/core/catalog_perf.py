"""Latency guards for large catalogue rebuilds."""
from contextlib import contextmanager
import gc
import sys
import threading

FREEZE_MIN_YOUNG=50_000
_GC_STATE_LOCK=threading.Lock()
_GC_DEPTH=0
_GC_RESTORE=False


@contextmanager
def defer_cyclic_gc():
    """Keep cyclic GC disabled until *all* overlapping catalogue workers leave.

    A per-context ``was_enabled`` flag is not enough. Two worker threads could overlap:
    the first one leaving re-enabled GC while the second was still allocating a large
    JSON tree. A depth counter coordinates the process-global collector without serialising the
    workers themselves.
    """
    global _GC_DEPTH,_GC_RESTORE
    with _GC_STATE_LOCK:
        if _GC_DEPTH==0:
            _GC_RESTORE=gc.isenabled()
            if _GC_RESTORE:gc.disable()
        _GC_DEPTH+=1
    try:
        yield
    finally:
        with _GC_STATE_LOCK:
            _GC_DEPTH=max(0,_GC_DEPTH-1)
            if _GC_DEPTH==0 and _GC_RESTORE:
                try:
                    if gc.get_count()[0]>=FREEZE_MIN_YOUNG:gc.freeze()
                except Exception:  # pragma: no cover - CPython provides freeze since 3.7
                    pass
                gc.enable();_GC_RESTORE=False


@contextmanager
def catalog_worker_guard():
    """Favor the Decky event-loop thread during the CPU-heavy merge transaction."""
    old_interval=sys.getswitchinterval()
    tightened=old_interval>0.001
    if tightened:sys.setswitchinterval(0.001)
    try:
        with defer_cyclic_gc():yield
    finally:
        if tightened:sys.setswitchinterval(old_interval)
