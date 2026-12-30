"""The installed games' updates, looked for at rest.

Automatic updates start from a catalogue synchronisation, and the synchronisation at startup is off by default: the
switch « automatic game updates » could stay on for weeks with nothing checked. Once a day, at rest, the catalogue is
now synchronised when automatic updates are on (for every game or for one), and sooner when an installation met a
release its source no longer publishes (release_still_published.py). At rest means: no game running, no transfer, inside
the update hours, no other catalogue work.

A synchronisation a game stopped is taken up again soon after it (``resume_held``): it waited for the next look, up to a
quarter of an hour, measured on a console with nothing else to do. The console is at rest ``SETTLE_S`` first, so a game
closed and started again, or another one, does not cross it; one stopped again by a game waits for a longer rest, so that
short games one after the other do not start it over each time. The date of the last check is the catalogue's synchronisation date
(``synced_at``), which the settings show under the switch."""
import asyncio
import time

CHECK_EVERY_S = 24 * 3600      # A check a day
STALE_AFTER_S = 3600           # A release found gone: the copy is checked again within the hour
RETRY_AFTER_S = 3 * 3600       # A check that did not finish is not started again before
LOOK_EVERY_S = 15 * 60         # How often the conditions are looked at
HELD_LOOK_S = 20               # How often, while a synchronisation stopped by a game waits
SETTLE_S = 45                  # The rest it waits for after the game
SOON_ONCE_S = 3600             # Taken up that soon once an hour; a second time waits for LOOK_EVERY_S of rest


def updates_wanted(settings, game_configs):
    """Automatic updates on for every game, or for one of them."""
    if (settings or {}).get('auto_updates'):
        return True
    return any(isinstance(cfg, dict) and cfg.get('auto_update') == 'on' for cfg in (game_configs or {}).values())


def check_due(now, synced_at, tried_at, stale, wanted):
    """A check is due when updates are wanted (or the copy is known stale) and the last one is old enough."""
    if not (wanted or stale):
        return False
    if now - float(tried_at or 0) < RETRY_AFTER_S:
        return False
    age = now - float(synced_at or 0)
    return age >= (STALE_AFTER_S if stale else CHECK_EVERY_S)


def at_rest(app):
    """No game, no transfer, inside the update hours, no catalogue work running."""
    from .transfer_events import transfers_active
    with app._controller_lock:
        if app._active_apps and not app.settings.get().get('catalog_sync_while_playing'):
            return False
    if transfers_active(app) or not app.update_window_open():
        return False
    threads = ('_catalog_sync_thread', '_catalog_enrich_thread', '_metadata_thread', '_source_refresh_thread')
    return not any(getattr(app, name, None) is not None and getattr(app, name).is_alive() for name in threads)


def look_once(app, now=None):
    """Starts a synchronisation when one is due and the console is at rest; the reason it did not, otherwise."""
    now = time.time() if now is None else now
    settings = app.settings.get()
    try:
        configs = (app.extras._doc().get('games') or {})
    except Exception:
        configs = {}
    stale, held = bool(getattr(app, '_catalog_index_stale', False)), bool(getattr(app, '_catalog_sync_held', False))   # held: stopped by a game
    info = app.catalog.info() or {}
    if not held and not check_due(now, info.get('synced_at'), getattr(app, '_freshness_tried_at', 0), stale, updates_wanted(settings, configs)):
        return 'not-due'
    if not at_rest(app):
        return 'busy'
    app._freshness_tried_at = now
    app._catalog_sync_held = False
    result = app.start_catalog_sync_job('resume' if held else 'freshness')
    if result.get('ok'):
        app._catalog_index_stale = False
        if held:
            app._catalog_sync_resumed_at = now
        app.logs.add('info', 'catalog freshness: synchronisation started at rest')
        return 'started'
    if held:
        app._catalog_sync_held = True   # another catalogue work came first: still to take up
    return 'refused'


def resume_held(app, now=None):
    """Takes up the synchronisation a game stopped, once the console has rested; the reason it did not, otherwise."""
    now = time.time() if now is None else now
    if not getattr(app, '_catalog_sync_held', False):
        app._catalog_rest_since = 0
        return 'not-held'
    if not at_rest(app):
        app._catalog_rest_since = 0
        return 'busy'
    since = getattr(app, '_catalog_rest_since', 0) or now
    app._catalog_rest_since = since
    again = now - float(getattr(app, '_catalog_sync_resumed_at', 0) or 0) < SOON_ONCE_S
    if now - since < (LOOK_EVERY_S if again else SETTLE_S):
        return 'settling'
    app._catalog_rest_since = 0
    return look_once(app, now)


async def freshness_loop(app):
    """Runs while GameDeck runs; stop() cancels it."""
    looked = time.monotonic()
    while not app._maintenance_stop.is_set():
        await asyncio.sleep(min(HELD_LOOK_S, LOOK_EVERY_S))
        if app._maintenance_stop.is_set():
            return
        held = bool(getattr(app, '_catalog_sync_held', False))
        if not held and time.monotonic() - looked < LOOK_EVERY_S:
            continue
        try:
            if held:
                await asyncio.to_thread(resume_held, app)
            else:
                looked = time.monotonic()
                await asyncio.to_thread(look_once, app)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            await asyncio.to_thread(app.logs.add, 'warning', f'catalog freshness: {exc}')
