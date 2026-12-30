"""Achievements of GameDeck's games that have no Steam: read at the end of a session, kept, shown.

For a game
GameDeck installed, its Steam emulator keeps the unlocks in a file (`core/achievement_files`); this domain reads it
when the game ends — Steam's own app-lifetime event, already sent to `catalog_session_event` — and nowhere else during
a game: nothing is armed, watched or polled while it runs. The names come from the edition or from Steam
(`core/achievement_names`), fetched only once the game is over; the result is the shared file of
`core/achievement_record` and the answer the interface turns into its toast and its game page section.
"""
from __future__ import annotations

from ..core import achievement_files as files
from ..core import achievement_names as names
from ..core import achievement_record as records
from ..core.redaction import redact_text


def _playing(app):
    lock, active = getattr(app, '_controller_lock', None), getattr(app, '_active_apps', None)
    if lock is None or active is None:
        return False
    with lock:
        return bool(active)


def _layout(app, game):
    cache = getattr(app, '_achievement_layouts', None)
    if cache is None:
        cache = app._achievement_layouts = {}
    key, where = str(game.get('id') or ''), str(game.get('install_dir') or '')
    if key not in cache or cache[key][0] != where:   # one bounded walk per game and plugin lifetime
        cache[key] = (where, files.scan_layout(where))
    return cache[key][1]


def _game(app, app_id):
    entry = app.catalog.by_appid(app_id)
    if not entry or not entry.get('installed_game_id') or entry.get('adopted_external'):
        return None, None
    game = app.library.get(entry['installed_game_id'])
    return entry, game if isinstance(game, dict) else None


def refresh(app, app_id, *, network, since=0):
    """``(record, fresh unlocks)`` of the game behind this Steam shortcut, the shared file updated; ``(None, [])``
    when it has no emulator file. ``network``: Steam's definitions may be fetched (never while a game runs)."""
    entry, game = _game(app, app_id)
    if not game:
        return None, []
    layout = _layout(app, game)
    found = files.find({**game, 'store_appid': entry.get('store_appid') or game.get('store_appid')}, app.home, layout)
    previous = records.load(app.runtime_dir, app_id)
    if not found:
        return previous, []
    language = names.steam_language()
    local = names.local_definitions(layout.get('settings'), language)
    steam = names.steam_definitions(records.folder(app.runtime_dir), found['appid'], language, network=network and not _playing(app))
    info = {'appid': app_id, 'steam_appid': found['appid'], 'catalog_id': entry.get('id'), 'title': entry.get('title') or game.get('title'),
            'source': found['kind']}
    record = records.build(info, files.read(found), local, steam, language)
    if not record['items']:
        return previous, []
    fresh = records.fresh_unlocks(record, previous, since)
    if not records.same(record, previous):
        records.save(app.runtime_dir, record)
    return record, fresh


def after_session(app, app_id, running, result):
    """At the end of a GameDeck game, the achievements it unlocked join the answer: ``achievements`` = {appid, total,
    unlocked, source, named, toast, new: [{id, name, description, icon}]}. Nothing is fetched here (one small file read)."""
    if running or not isinstance(result, dict):
        return result
    try:
        entry, game = _game(app, app_id)
        last = app.steam.launch_result(game, 600) if game and getattr(app, 'steam', None) else {}
        record, fresh = refresh(app, app_id, network=False, since=int((last or {}).get('started_at') or 0))
        if not record:
            return result
        said = {'appid': record['appid'], 'total': record['total'], 'unlocked': record['unlocked'], 'source': record['source'],
                'named': record['definitions'] != 'none', 'toast': app.settings.get().get('toast_notifications', True) is not False,
                'new': [{k: x[k] for k in ('id', 'name', 'description', 'icon')} for x in fresh[:20]], 'new_count': len(fresh)}
        if fresh:
            app.logs.add('info', f"succès · {record['title'][:80]} · {len(fresh)} nouveau(x) · {record['unlocked']}/{record['total']} · {record['source']}")
        return {**result, 'achievements': said}
    except Exception as exc:
        app.logs.add('warning', f'succès en fin de session : {redact_text(exc)}')
        return result


def game_achievements(app, app_id):
    """The record of one game for its page or for NovaHome. During a game, only what is already kept (nothing read)."""
    if _playing(app):
        return {'ok': True, 'record': records.load(app.runtime_dir, app_id), 'kept': True}
    record, _ = refresh(app, app_id, network=True)
    return {'ok': True, 'record': record}


def achievements_index(app):
    return {'ok': True, 'items': records.index(app.runtime_dir)}
