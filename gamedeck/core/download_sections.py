from .source_identity import apply_installed_identity
import hashlib
"""Compact read-only session history and source-pinned update proposals."""
from .steam_session import steam_session
from .update_origin import update_sources, installed_channel
from .versioning import newest_source

LIMIT = 40


def sections(app, jobs, catalog):
    session = steam_session(app.home)
    library = [g for g in app.library.list() if isinstance(g, dict)]
    by_id = {str(g.get('id') or ''): g for g in library}
    completed = {}
    def summary(row, game, entry):
        return {'id': str(row.get('id') or ''), 'kind': 'completed', 'status': 'installed',
                'title': game.get('title') or entry.get('title') or 'GameDeck',
                'catalog_id': game.get('catalog_id'), 'steam_appid': game.get('steam_appid') or (entry.get('steam_appid') if str(entry.get('installed_game_id') or '') == str(game.get('id') or '') else None),
                'store_appid': entry.get('store_appid'), 'artwork': entry.get('artwork') or game.get('artwork') or {},
                'version': row.get('version') or game.get('version'), 'origin_source': row.get('origin_source') or game.get('origin_source') or entry.get('installed_origin_source'),
                'completed_at': row.get('completed_at'), 'installed_game_id': game.get('id'),
                'update_mode': bool(row.get('update_mode')),
                # A finished update says it was automatic, from which version, and that a copy to go back to is kept
                'automatic_update': row.get('automatic_update') is True, 'from_version': row.get('update_from_version') or '',
                'rollback_kept': bool(row.get('update_snapshot'))}
    for row in jobs:
        game = by_id.get(str(row.get('installed_game_id') or ''))
        if not game or not session or row.get('trial') is True or row.get('status') != 'installed' or row.get('completed_session_id') != session:
            continue
        if not row.get('completed_at') or row.get('native_completed_hidden'):
            continue
        gid = str(game['id'])
        if gid not in completed or row['completed_at'] > completed[gid]['completed_at']:
            completed[gid] = summary(row, game, catalog.get(str(game.get('catalog_id') or '')) or {})
    for game in library:
        mark = game.get('download_completion') or {}
        if not session or mark.get('completed_session_id') != session or not mark.get('completed_at'):
            continue
        gid = str(game['id'])
        if gid not in completed or mark['completed_at'] > completed[gid]['completed_at']:
            completed[gid] = summary({**mark, 'id': 'completion:' + hashlib.sha256(gid.encode()).hexdigest()[:24]}, game, catalog.get(str(game.get('catalog_id') or '')) or {})
    busy, busy_games = set(), set()
    for job in jobs:
        if job.get('status') in {'installed', 'cancelled', 'canceled', 'error', 'failed', 'removed', 'torrent-error'}:
            continue
        if job.get('catalog_id'):busy.add(str(job['catalog_id']))
        for key in ('installed_game_id', 'update_target_game_id'):
            if job.get(key):busy_games.add(str(job[key]))
    updates = []
    for game in library:
        cid = str(game.get('catalog_id') or '')
        if not cid or cid in busy or game.get('install_present') is False or game.get('installation_state') in {'offline', 'missing', 'degraded'}:
            continue
        entry = dict(catalog.get(cid) or {})
        if not entry or str(entry.get('installed_game_id') or '') != str(game.get('id') or ''):
            continue
        entry.update(installed_source=game.get('catalog_provider') or game.get('source'),
                     installed_source_id=game.get('catalog_source_id'), installed_origin_source=game.get('origin_source'))
        apply_installed_identity(entry,game)
        version = str(entry.get('installed_version') or '')
        source = newest_source(update_sources(entry), version) if version else None
        if source:
            updates.append({**summary({'id': 'update:' + cid}, game, entry), 'kind': 'update', 'status': 'update-available',
                            'installed_version': version, 'version': source.get('version'), 'provider': source.get('provider'),
                            'source_id': source.get('id'), 'origin_source': source.get('origin_source') or installed_channel(entry).get('label'),
                            # The line says the new version's size and date, not the group's name and raw builds
                            'update_size': source.get('size_bytes'), 'update_date': next((str(source.get(k)) for k in ('published_at', 'upload_date', 'updated_at') if source.get(k)), '')})
    done = sorted((row for row in completed.values() if str(row.get('catalog_id') or '') not in busy and
                   str(row.get('installed_game_id') or '') not in busy_games), key=lambda x: (-x['completed_at'], x['id']))
    updates.sort(key=lambda x: (str(x.get('title') or '').casefold(), x['id']))
    return {'completed': done[:LIMIT], 'completed_count': len(done), 'updates': updates[:LIMIT], 'updates_count': len(updates)}
