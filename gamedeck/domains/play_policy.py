"""What GameDeck's downloads do while a game runs (Settings › Downloads › « While a game runs »).

- **Paused** (key ``pause_downloads_while_playing``): the running torrents and direct downloads are paused
  when a game starts, and only those GameDeck paused resume when the last game ends.
- **Limited to 2, 5 or 10 MB/s** (key ``download_limit_while_playing``): see
  ``core/play_rate_limit.py``.

The catalogue's update stops when a game starts and is taken up again at rest (domains/freshness.py), unless the player lets it go on
(key ``catalog_sync_while_playing``: at low priority, core/process_priority.py).

Moved out of ``control_operations.py`` / ``control.py`` so that both stay within their architecture budget.
"""
from ..core.i18n import tr
from ..core.redaction import redact_text


def limiter(app):
    """The app's :class:`PlayLimit`, made on first use (None for an object without settings or qBittorrent)."""
    found = getattr(app, 'play_limit', None)
    if found is None and getattr(app, 'settings_dir', None) is not None and getattr(app, 'qbit', None) is not None:
        from ..core.play_rate_limit import PlayLimit
        from ..core.store import JsonStore
        logs = getattr(app, 'logs', None)
        found = app.play_limit = PlayLimit(JsonStore(app.settings_dir / 'play-download-limit.json', {}), lambda: app.qbit.client(),
                                           logs.add if logs is not None else None)
    return found


def follow(app, playing=None):
    """Set or take off the speed limit; ``playing`` None reads whether a game runs now."""
    limit = limiter(app)
    if limit is None:
        return None
    if playing is None:
        with app._controller_lock:
            playing = bool(app._active_apps)
    cfg = app.settings.get()
    mb = 0 if cfg.get('pause_downloads_while_playing') else int(cfg.get('download_limit_while_playing') or 0)
    try:
        return limit.apply(mb) if playing and mb else limit.restore()
    except Exception as ex:
        app.logs.add('warning', tr(f'limite en jeu : {redact_text(ex)}', f'in-game limit: {redact_text(ex)}'))
        return None


def pause_running(app):
    for job in app.torrent_pipeline.list(True):
        if str(job.get('status') or '') in {'queued', 'downloading'}:
            done = app.torrent_pipeline.pause(job.get('id'))
            if done.get('ok'):
                app._paused_for_play.add(str(job.get('id')))
    app._save_play_paused()


def transition(app, was, now):
    """A game started (``now``) or the last one ended."""
    if was != now:
        follow(app, now)
    if now and not was and not app.settings.get().get('catalog_sync_while_playing'):
        from ..core.catalog_sync_child import hold_sync
        if hold_sync(app):app.logs.add('info', 'catalog sync: held for the game, taken up again at rest')
    if app.settings.get().get('pause_downloads_while_playing'):
        if now and not was:
            pause_running(app)
        elif was and not now:
            app._resume_play_paused()
    elif not now and app._paused_for_play:
        app._resume_play_paused()  # setting switched off mid-game


def settings_changed(app, patch):
    """A change of « While a game runs » counts at once, also during a game."""
    patch = patch if isinstance(patch, dict) else {}
    if 'pause_downloads_while_playing' in patch:
        enabled = bool(app.settings.get().get('pause_downloads_while_playing'))
        with app._controller_lock:
            active = bool(app._active_apps)
        if enabled and active:
            pause_running(app)
        elif not enabled and app._paused_for_play:
            app._resume_play_paused()
    if {'download_limit_while_playing', 'pause_downloads_while_playing'} & set(patch):
        follow(app)


def after_play(app):
    """After a sleep or a restart with no game running: what the last game paused or limited is given back."""
    out = {}
    if app._paused_for_play:
        app._resume_play_paused()
        out['resumed_after_play'] = True
    limit = limiter(app)
    if limit is not None and limit.pending():
        out['play_limit_restored'] = limit.restore().get('restored', False)
    return out
