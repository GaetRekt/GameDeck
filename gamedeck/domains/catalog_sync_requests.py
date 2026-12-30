"""A synchronisation asked for while another one runs.

It used to wait for the running one and take its result, even when a source had been added since that one started:
the games of the new source only appeared at the synchronisation after. Seen as a bench failing
one run in three — a fresh backend runs a short synchronisation of its own when it starts, still alive some thirty
milliseconds after it says it is ready, and a source added in that time was missed by the one asked for next.

The running synchronisation now notes that the sources changed and runs once more before it ends. The sources are
« the same » while the manager's map of providers is the same object: it is replaced whole at every change.

`began`, `sources_changed`, `running`, `asked_while_running` and `once_more` are called with the start lock held.
"""
import asyncio
from ..core.i18n import tr

_STOPPED = ('Synchronisation interrompue par arrêt GameDeck', 'Sync interrupted by GameDeck shutting down')


def began(app):
    """A synchronisation starts, or runs once more: it works from the sources as they are now."""
    app._catalog_sync_sources = app.providers.providers
    app._catalog_sync_again = False
    app._catalog_sync_ending = False


def sources_changed(app):
    return getattr(app, '_catalog_sync_sources', None) is not app.providers.providers


def running(app):
    thread = app._catalog_sync_thread
    return bool(thread and thread.is_alive() and not getattr(app, '_catalog_sync_ending', False))


def asked_while_running(app):
    if sources_changed(app): app._catalog_sync_again = True


def once_more(app):
    """From the worker, its pass done: True to run again, False when it ends — a request that comes after that
    starts a new synchronisation instead of joining this one."""
    if getattr(app, '_catalog_sync_again', False) and not app._maintenance_stop.is_set():
        began(app)
        return True
    app._catalog_sync_ending = True
    return False


def ended(app):
    """The worker stops on an error: a request that comes now starts a new synchronisation."""
    with app._catalog_start_lock: app._catalog_sync_ending = True


def run_passes(app, progress, done):
    """The worker's passes. `done(result)` is called with the start lock held, so that no request can slip between
    the last look at the sources and the end of the synchronisation."""
    while True:
        if app._maintenance_stop.is_set(): raise RuntimeError(tr(*_STOPPED))
        app._catalog_job_patch('sync', {'phase': 'syncing', 'current': tr('Synchronisation des sources', 'Syncing the sources')})
        result = asyncio.run(app.sync_catalog(progress=progress))
        if app._maintenance_stop.is_set(): raise RuntimeError(tr(*_STOPPED))
        with app._catalog_start_lock:
            if once_more(app): continue
            done(result)
            return result
