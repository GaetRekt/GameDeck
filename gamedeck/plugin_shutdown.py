"""Observable teardown with a deadline independent of cancellation cooperation."""
import asyncio
import logging
import sys
import time
from .core.runtime_metrics import count, span

LOG = logging.getLogger('GameDeck.lifecycle')


def _logger():
    # Decky configures its plugin logger, not necessarily the Python root logger.
    return getattr(sys.modules.get('decky'), 'logger', LOG)


def _log(level, message, *args):
    try:
        getattr(_logger(), level)(message, *args)
    except Exception:
        # Logging failure must not prevent cooperative shutdown or cleanup.
        count('lifecycle.log_error')


def signal_runtime_stop(app):
    modes = getattr(app, 'launch_modes', None)
    if modes is not None:modes.signal_stop()
    from .providers.gamesourcehub_downloads import stop_unit_lookups
    header_waits = stop_unit_lookups(getattr(getattr(app,'providers',None),'providers',{}).values())
    for name in ('_maintenance_stop', '_metadata_shutdown', '_metadata_cancel'):
        event = getattr(app, name, None)
        if event is not None:
            event.set()
    from .core.catalog_sync_child import signal_children
    children=signal_children(app) if app is not None else 0   # A synchronisation does not outlive the backend that asked for it
    if children:_log('info', 'catalogue process stop requested=%d', children)
    dependency_stop=getattr(getattr(app,'dependencies',None),'request_shutdown',None)
    if callable(dependency_stop):dependency_stop()
    _log('info', 'gsh HTTP header wait cancellation requested=%d', header_waits)
    _log('info', 'worker stop intent begin')


async def stop_app_bounded(plugin, timeout=1.5):
    task = asyncio.create_task(plugin.app.stop(), name='gamedeck-stop')
    plugin._shutdown_task = task  # keep an observable owner if cancellation is delayed
    started = time.monotonic()
    _log('info', 'app.stop begin budget_ms=%d', timeout*1000)
    try:
        with span('lifecycle.app_stop'):
            done, _ = await asyncio.wait({task}, timeout=timeout)
        if not done:
            count('lifecycle.app_stop_timeout')
            _log('warning', 'app.stop deadline elapsed_ms=%d; cancellation requested', (time.monotonic()-started)*1000)
            task.cancel()
            # asyncio.wait_for waits for acknowledgement of cancellation. A cleanup
            # coroutine may suppress that cancellation: never await it without a bound.
            task.add_done_callback(_consume_stop_result)
            return
        _consume_stop_result(task)
    except BaseException:
        task.cancel()
        task.add_done_callback(_consume_stop_result)
        raise
    finally:
        _log('info', 'app.stop wait finished elapsed_ms=%d pending=%s', (time.monotonic()-started)*1000, not task.done())


def _consume_stop_result(task):
    if task.cancelled():
        return
    exc = task.exception()
    if exc is not None:
        count('lifecycle.app_stop_error')
        _log('warning', 'app.stop failed type=%s', type(exc).__name__)


async def shutdown_step(name, fn, *args):
    started = time.monotonic()
    _log('info', 'cleanup %s begin', name)
    try:
        with span('lifecycle.'+name):
            return await asyncio.to_thread(fn, *args)
    finally:
        _log('info', 'cleanup %s end elapsed_ms=%d', name, (time.monotonic()-started)*1000)
