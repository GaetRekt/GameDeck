"""Bounded, URL-free operation counters; no background work or persistence."""
import asyncio
import functools
import os
import re
import threading
import time
from contextlib import contextmanager
from pathlib import Path

# Keep at least32 slots for dynamic routes/lifecycle beyond the shipped static names.
MAX_OPERATIONS = 160
_LOCK = threading.Lock()
_DATA = {}
_DROPPED = 0


def count(name, amount=1):
    global _DROPPED
    if not re.fullmatch(r'[a-z][a-z0-9_.]{0,63}', name):
        return
    with _LOCK:
        if name not in _DATA:
            if len(_DATA) >= MAX_OPERATIONS:
                _DROPPED += 1
                return
            _DATA[name] = {'count': 0, 'calls': 0, 'errors': 0, 'cancelled': 0,
                           'wall_ms': 0., 'max_ms': 0., 'last_ms': 0.}
        _DATA[name]['count'] += max(0, int(amount))


def _memory_kib():
    try:
        values = dict(line.split(':', 1) for line in Path('/proc/self/status').read_text().splitlines())
        return {key: int(values[key].split()[0]) for key in ('VmRSS', 'VmHWM')}
    except (OSError, KeyError, ValueError):
        return None


@contextmanager
def span(name, *, memory=False):
    before = _memory_kib() if memory else None
    start = time.perf_counter()
    outcome = 'ok'
    count(name, 0)
    with _LOCK:
        if name in _DATA: _DATA[name]['active'] = _DATA[name].get('active', 0) + 1
    try:
        yield
    except BaseException as exc:
        outcome = 'cancelled' if isinstance(exc, asyncio.CancelledError) else 'errors'
        raise
    finally:
        elapsed = (time.perf_counter()-start)*1000
        after = _memory_kib() if memory else None
        with _LOCK:
            row = _DATA.get(name)
            if row is not None:
                row['active'] = max(0, row.get('active', 1) - 1)
                row['calls'] += 1
                row['wall_ms'] += elapsed
                row['max_ms'] = max(row['max_ms'], elapsed)
                row['last_ms'] = elapsed
                if outcome != 'ok':
                    row[outcome] += 1
                if before is not None and after is not None:
                    # Process-wide observations, not allocations owned by this thread.
                    row['memory_samples'] = row.get('memory_samples', 0) + 1
                    row['rss_start_kib'] = before['VmRSS']
                    row['rss_end_kib'] = after['VmRSS']
                    row['max_rss_increase_kib'] = max(row.get('max_rss_increase_kib', 0), after['VmRSS'] - before['VmRSS'])
                    row['max_hwm_increase_kib'] = max(row.get('max_hwm_increase_kib', 0), after['VmHWM'] - before['VmHWM'])


def observed(name, *, memory=False):
    def decorate(fn):
        @functools.wraps(fn)
        def wrapped(*args, **kwargs):
            with span(name, memory=memory):
                return fn(*args, **kwargs)
        return wrapped
    return decorate


def observed_async(name):
    def decorate(fn):
        @functools.wraps(fn)
        async def wrapped(*args, **kwargs):
            with span(name):
                return await fn(*args, **kwargs)
        return wrapped
    return decorate


def snapshot(*, include_state=False):
    with _LOCK:
        rows = {name: dict(row) for name, row in _DATA.items()}
        return (rows, {'limit':MAX_OPERATIONS, 'registered':len(rows), 'saturated':len(rows)>=MAX_OPERATIONS, 'dropped_updates':_DROPPED}) if include_state else rows


def runtime_snapshot(app=None, loop=None):
    operations, registry = snapshot(include_state=True)
    result = {'operations': operations, 'operations_registry': registry, 'pid': os.getpid()}
    from .gsh_api_diagnostics import snapshot as api_snapshot
    result['gsh_api'] = api_snapshot()
    from .runtime_process_probe import process_probe, loader_socket_identity, provider_cache_probe
    result['runtime_probe'] = process_probe()
    result['provider_caches'] = provider_cache_probe(app)
    result['loader_socket_code'] = loader_socket_identity()
    from .decky_socket_compat import eof_compat_status
    result['loader_eof_compat'] = eof_compat_status()
    try:
        status = dict(line.split(':', 1) for line in Path('/proc/self/status').read_text().splitlines())
        result['process'] = {key: int(status[key].strip().split()[0]) for key in ('VmRSS', 'VmHWM', 'Threads')}
        result['process']['fds'] = len(list(Path('/proc/self/fd').iterdir()))
    except (OSError, KeyError, ValueError):
        result['process'] = {}
    if loop is not None:
        result['pending_tasks'] = sum(not task.done() for task in asyncio.all_tasks(loop))
    from .catalog_parse_probe import catalog_state
    result['catalog'] = catalog_state(getattr(app, 'catalog', None))
    from .catalog_metadata_deferred import deferred_state
    result['metadata_waiting'] = deferred_state(getattr(app, 'catalog', None))
    from .catalog_sessions import sessions_state; result['sessions_waiting'] = sessions_state(getattr(app, 'catalog', None))
    # Copy only numeric counters; never media keys, provider URLs, IDs or tokens.
    media = getattr(getattr(app, 'gsh_media', None), 'metrics', {})
    result['media'] = {k: int(v) for k, v in list(media.items())[:32] if isinstance(v, (int, float))}
    pages = getattr(getattr(app, 'library_manager', None), '_pages', None)
    result['library_pages'] = {'entries': len(getattr(pages, '_pages', {})), 'encoded_bytes': getattr(pages, '_bytes', 0)}
    selections = getattr(pages, '_selections', None)
    result['library_pages'].update(selection_entries=len(getattr(selections, '_entries', {})), selection_bytes=getattr(selections, '_bytes', 0))
    result['stop_signals'] = {name: bool(getattr(app, name, None) and getattr(app, name).is_set()) for name in ('_maintenance_stop', '_metadata_shutdown', '_metadata_cancel')}
    diagnostic=getattr(app,'_target_smoke_progress',{}) or {}
    result['target_smoke']={key:diagnostic.get(key) for key in ('stage','done','total')}
    return result
