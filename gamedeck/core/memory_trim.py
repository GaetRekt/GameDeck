"""Give freed heap memory back to the system after very large releases.

CPython hands objects larger than 512 bytes (every catalogue row dict) to the C
allocator.  After a 100k-game catalogue parse is released, glibc keeps the freed pages
in its heap: measured on a 450 MiB GameSourceHub source, the backend stayed at 1.4 GiB
RSS although ~900 MiB were live.  ``malloc_trim(0)`` returns them in ~50 ms; ctypes
releases the GIL for the call, so Decky's event loop keeps running.
"""
from __future__ import annotations

import threading
import time

_LOCK = threading.Lock()
_LAST = [0.0]
_TRIM = [None]   # resolved lazily: False when unavailable (musl, macOS, tests)


def _resolve():
    if _TRIM[0] is None:
        try:
            import ctypes
            import ctypes.util
            libc = ctypes.CDLL(ctypes.util.find_library('c') or 'libc.so.6')
            fn = libc.malloc_trim
            fn.argtypes = [ctypes.c_size_t]
            fn.restype = ctypes.c_int
            _TRIM[0] = fn
        except Exception:
            _TRIM[0] = False
    return _TRIM[0]


def trim_process_memory(min_interval=20.0):
    """Return free heap pages to the OS; rate-limited, never raises.  True when it ran."""
    fn = _resolve()
    if not fn:
        return False
    with _LOCK:
        now = time.monotonic()
        if now - _LAST[0] < float(min_interval):
            return False
        _LAST[0] = now
    try:
        from .memory_forget import forget_all;forget_all()   # What would keep the freed arenas from coming back
        from .runtime_metrics import span
        with span('memory.malloc_trim'):
            fn(0)
        return True
    except Exception:
        return False


__all__ = ['trim_process_memory']
