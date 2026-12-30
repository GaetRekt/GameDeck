"""Process-local EOF compatibility for the measured Decky socket implementation.

No loader files, signal handlers or other plugin processes are changed. Unknown
bytecode is left alone. A real closed reader must not feed an unbounded stream
of empty messages into Decky's listener, starving its own shutdown coroutine.
"""
import asyncio
import functools
import hashlib
import sys

FINGERPRINTS = {'90cf17caa34e8c2d191de52cd7080b1481cdf336174557f24fe046ae7c68df97'}
_STATE = {'applied_classes': 0, 'unknown_classes': 0, 'closed_readers': 0, 'reset_readers': 0}


def _patch_socket_class(cls):
    original = getattr(cls, '_read_single_line', None)
    if getattr(original, '__gamedeck_eof_guard__', False):
        return False
    code = getattr(original, '__code__', None)
    if code is None or hashlib.sha256(code.co_code).hexdigest() not in FINGERPRINTS:
        _STATE['unknown_classes'] += 1
        return False
    @functools.wraps(original)
    async def read_line(self, reader):
        try:
            line = await original(self, reader)
        except ConnectionResetError:
            # The peer has closed this connection irrecoverably. End only its
            # listener task, like EOF; other connections and _unload keep running.
            _STATE['reset_readers'] += 1
            raise asyncio.CancelledError from None
        if line == '' and reader.at_eof():
            _STATE['closed_readers'] += 1
            # A cancelled server-connection task creates no empty-message callback,
            # logs no unhandled exception, and lets Decky's queued _unload execute.
            # Partial final lines and normal blank lines retain the original contract.
            raise asyncio.CancelledError
        return line
    read_line.__gamedeck_eof_guard__ = True
    cls._read_single_line = read_line
    _STATE['applied_classes'] += 1
    return True


def enable_eof_compat():
    seen = set()
    for name, module in list(sys.modules.items()):
        if name not in {'decky_loader.localplatform.localsocket', 'localplatform.localsocket'}:
            continue
        cls = getattr(module, 'UnixSocket', None)
        if cls is None or cls in seen:
            continue
        seen.add(cls)
        _patch_socket_class(cls)
    return dict(_STATE)


def eof_compat_status():
    return dict(_STATE)
