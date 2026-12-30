"""Push transfer state to the UI (Decky events) instead of having every surface poll.

Before: the background notifier (3–10 s), each Steam game page (0.9–4 s), the Downloads
panel (0.9–2.5 s) and the QAM screens each polled the backend, often for the same data.
Now one backend loop builds the Downloads feed — every 1.5 s while a transfer is active,
every 10 s otherwise — and emits ``gamedeck_transfers`` only when it changed (plus a
10 s heartbeat so the UI knows the push is alive and can slow its fallback polling).
"""
import asyncio
import time

from ..core.sleep_guard import moving

EVENT = 'gamedeck_transfers'
ACTIVE_S, IDLE_S, HEARTBEAT_S = 1.5, 10.0, 60.0
# With nothing running the feed only changes through GameDeck itself — which makes a transfer active — or from outside
# (qBittorrent's own interface). Building it asks qBittorrent and costs 48 ms on a console: it was most of the
# backend's processor time during a game. The feed is rebuilt every minute while idle, and
# at once when anything is or was active.
IDLE_REBUILD_S = 60.0
# While a game runs and nothing moves, one look every two minutes,
# no rebuild, no feed sent. A heartbeat without the feed (a few bytes) is the only thing sent with nothing changing: every
# minute out of a game, every two minutes in one, so the interface knows the push is alive and keeps its slow polling.
# `alive_s` tells it the longest gap. A write to the transfer lists (a download started from the menu during the game),
# the end of the game or its start wake the loop at once. An active transfer keeps its 1.5 s pace in game too.
GAME_S = 120.0
LOG_REPEAT_S = 300.0
_IDLE_DOWNLOAD = {'complete', 'cancelled', 'error', 'failed'}
_LIVE_TORRENT = {'queued', 'downloading', 'verifying', 'installing', 'extracting'}


def _number(value):
    try:
        return float(value or 0)
    except (TypeError, ValueError, OverflowError):
        return 0.0


def _shown_progress(row):
    status = str(row.get('status') or '')
    # A direct/torrent payload is normally already at 100% while the game is being
    # extracted. Using ``progress or install_progress`` therefore froze push updates at
    # 100 during the exact phase where the user needs extraction progress.
    value = row.get('install_progress') if status == 'installing' else row.get('progress')
    return round(_number(value), 1)


def feed_signature(feed):
    items = (feed or {}).get('items') or []
    rows = []
    for x in items:
        if not isinstance(x, dict):
            continue
        rows.append(
            f"{x.get('id')}:{x.get('status')}:{_shown_progress(x)}:{x.get('state') or ''}:"
            f"{round(_number(x.get('dlspeed')))}:{round(_number(x.get('upspeed')))}:{round(_number(x.get('install_speed')))}:{x.get('install_eta') or ''}:{x.get('install_message') or ''}:{bool(x.get('install_progress_indeterminate'))}:{int(_number(x.get('install_elapsed'))) // 3}:"
            f"{x.get('install_stage') or ''}:{_number(x.get('install_stage_progress'))}:{_number(x.get('install_progress_observed_at'))}:{_number(x.get('install_bytes_done'))}:{_number(x.get('install_bytes_total'))}:"
            f"{bool(x.get('progress_indeterminate'))}:{_number(x.get('downloaded'))}:{_number(x.get('size'))}"
        )
    for section in ('completed', 'updates'):
        rows.extend(f"{section}:{r.get('id')}:{r.get('version')}:{r.get('source_id')}:{r.get('completed_at')}" for r in (feed or {}).get(section) or [] if isinstance(r, dict))
    return f"{round(_number((feed or {}).get('total_speed')))}|{round(_number((feed or {}).get('total_up')))}|" + '|'.join(rows)


def transfers_active(app):
    try:
        if any(str(j.get('status') or '') in _LIVE_TORRENT for j in (app.torrent_pipeline.list(False) or [])):
            return True
    except Exception:
        pass
    try:
        return any(str(d.get('status') or '') not in _IDLE_DOWNLOAD for d in (app.downloads.list() or []))
    except Exception:
        return False


def _playing(app):
    """The backend's own word that a game runs (catalog_session_event / reconcile_running_apps, fed by Steam)."""
    try:
        return bool(getattr(app, '_active_apps', None))
    except Exception:
        return False


def wake_transfer_pump(app):
    """Runs the push loop now instead of at its next slow look (any thread)."""
    wake = getattr(app, '_transfer_wake', None)
    if callable(wake):
        try:
            wake()
        except Exception:
            pass


def _listen_for_writes(app):
    loop, event = asyncio.get_running_loop(), asyncio.Event()

    def poke():
        try:
            loop.call_soon_threadsafe(event.set)
        except RuntimeError:   # the loop is closed: GameDeck is stopping
            pass
    try:
        app._transfer_wake = poke
    except Exception:
        pass
    for owner in (getattr(app, 'torrent_pipeline', None), getattr(app, 'downloads', None)):
        store = getattr(owner, 'store', None)
        if store is not None and hasattr(store, 'after_save'):
            store.after_save = poke
    return event


def start_transfer_pump(app):
    """The backend's push loop, with the sleep guard it holds while data really moves."""
    from ..core.sleep_guard import SleepGuard
    app.sleep_guard = SleepGuard(getattr(app, 'logs', None))
    return asyncio.create_task(transfer_event_pump(app), name='gamedeck-transfer-push')


async def transfer_event_pump(app, stop_event=None):
    stop_event = stop_event or getattr(app, '_maintenance_stop', None)
    guard = getattr(app, 'sleep_guard', None)   # The backend's own; a test app has none
    try:
        await _pump(app, stop_event, guard)
    finally:
        if guard is not None:
            guard.release()


async def _pump(app, stop_event, guard):
    last_sig, last_sent = None, 0.0
    was_active, was_playing = False, False
    feed, built_at = None, 0.0
    wake = _listen_for_writes(app)
    # A persistent failure (dead UI socket…) used to log one warning per 1.5 s,
    # flushing the 300-line journal and rotating gamedeck.log within minutes.
    last_error, last_error_at = '', -LOG_REPEAT_S
    while not (stop_event is not None and stop_event.is_set()):
        wake.clear()   # a write from now on asks for another pass
        emit = getattr(app, 'event_emitter', None)
        active, playing = False, _playing(app)
        if callable(emit):
            try:
                active = await asyncio.to_thread(transfers_active, app)
                now = time.monotonic()
                ended = was_playing and not playing   # the game is over: one fresh look, whatever the clock says
                if active or was_active or feed is None or ended or (not playing and now - built_at >= IDLE_REBUILD_S):
                    feed, built_at = await asyncio.to_thread(app.steam_downloads_feed), now
                    sig = feed_signature(feed)
                    if sig != last_sig:
                        await emit(EVENT, {**(feed or {}), 'pushed_at': time.time(), 'alive_s': GAME_S})
                        last_sig, last_sent = sig, now
                if now - last_sent >= (GAME_S if playing else HEARTBEAT_S):
                    await emit(EVENT, {'heartbeat': True, 'pushed_at': time.time(), 'alive_s': GAME_S})
                    last_sent = now
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # a dead UI websocket must never stop the loop
                message, now = f'push transferts : {exc}', time.monotonic()
                if message != last_error or now - last_error_at >= LOG_REPEAT_S:
                    last_error, last_error_at = message, now
                    try:
                        await asyncio.to_thread(app.logs.add, 'warning', message)
                    except Exception:
                        pass
        was_active, was_playing = active, playing
        try:  # No sleep while data really moves
            if guard is not None:
                await asyncio.to_thread(guard.hold, await asyncio.to_thread(moving, app, active))
        except Exception:
            pass
        try:  # Free the full catalogue parse once the SQLite index serves the hot reads
            await asyncio.to_thread(app.catalog.release_idle_cache)
        except Exception:
            pass
        if not active and not playing and getattr(app, 'artwork', None) is not None and getattr(app, 'settings_dir', None):
            try:  # The images of games neither installed nor seen for a month, a few at a time (core/artwork_room)
                from ..core.artwork_room import tick
                await asyncio.to_thread(tick, app)
            except Exception:
                pass
        release = getattr(getattr(app, 'providers', None), 'release_idle_memory', None)
        if callable(release):  # Expired provider snapshots (GameSourceHub full manifest)
            try:
                await asyncio.to_thread(release)
            except Exception:
                pass
        if active:   # an active transfer keeps its pace, in game too
            await asyncio.sleep(ACTIVE_S)
            continue
        # In game: the next heartbeat is the next look, so the interface never misses one; out of a game, every 10 s.
        rest = max(IDLE_S, GAME_S - (time.monotonic() - last_sent)) if playing else IDLE_S
        try:
            await asyncio.wait_for(wake.wait(), rest)
        except asyncio.TimeoutError:
            pass
