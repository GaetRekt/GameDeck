"""Stopping independently of Decky's event loop.

Decky stops a plugin with SIGTERM and closes its socket; it kills it five seconds later. Its own handler is a callback of
the event loop, and when the end of the socket is read first, its listener keeps that loop for itself: nothing was saved
and the plugin was killed. ``answer_sigterm`` answers between two instructions instead, stuck loop or not. The cleanup
runs once, on its own thread and its own loop, whoever asks for it first (``stop_once``)."""
import _thread
import asyncio
import os
import signal
import threading
import time
from .plugin_shutdown import _log, signal_runtime_stop, stop_app_bounded

SIGTERM_S = 2.5   # Decky kills after five seconds


def _run_stop(plugin, finished):
    """The whole cleanup, on its own thread: what waits for Decky's loop here would wait for ever."""
    async def stop():
        try:
            if plugin.app:
                await stop_app_bounded(plugin, SIGTERM_S - .3)
                task = plugin._shutdown_task
                plugin._stop_whole = task.done() and not task.cancelled() and task.exception() is None
        finally:
            finished.release()   # before asyncio.run waits for the threads the stop left behind
    try:
        updater = getattr(plugin, 'updater', None)
        if updater is not None:   # No file of the plugin is swapped from here; a swap under way is undone first
            updater.request_stop()
            lock = getattr(updater, '_lock', None)
            if lock is not None and lock.acquire(timeout=.5):
                lock.release()
        signal_runtime_stop(plugin.app)
    except Exception as exc:
        _log('warning', 'stop: %s', type(exc).__name__)
    try:
        asyncio.run(stop())
    except BaseException as exc:
        _log('warning', 'app.stop failed type=%s', type(exc).__name__)


def stop_once(plugin, timeout):
    """Cleans up, once for a plugin, and waits ``timeout`` seconds at most. True when all of it was done."""
    finished = plugin.__dict__.get('_stop_finished')
    if finished is None:
        # Not threading.Thread: this may interrupt Decky's thread while it holds one of that module's locks.
        plugin._stop_whole = not plugin.app
        finished = plugin._stop_finished = _thread.allocate_lock()
        finished.acquire()
        _thread.start_new_thread(_run_stop, (plugin, finished))
    if not finished.acquire(timeout=max(0, timeout)):
        return False
    finished.release()
    return plugin._stop_whole


def answer_sigterm(plugin):
    """Under Decky, on its main thread: SIGTERM cleans up and ends the process. In place of Decky's handler, which calls
    ``_unload`` — the same cleanup — and then ``_uninstall``, which GameDeck does not have."""
    if not os.environ.get('DECKY_PLUGIN_DIR') or threading.current_thread() is not threading.main_thread():
        return False
    owner = os.getpid()

    def handler(_signum, _frame):
        if os.getpid() != owner:   # a process forked from the plugin: the signal is for it alone
            signal.signal(signal.SIGTERM, signal.SIG_DFL)
            os.kill(os.getpid(), signal.SIGTERM)
            return
        started = time.monotonic()
        try:
            plugin._unloading = True
            over = stop_once(plugin, SIGTERM_S)
        except BaseException:
            over = False
        _log('info', 'SIGTERM: cleanup %s in %d ms', 'done' if over else 'not finished', (time.monotonic()-started)*1000)
        os._exit(0)
    signal.signal(signal.SIGTERM, handler)
    return True
