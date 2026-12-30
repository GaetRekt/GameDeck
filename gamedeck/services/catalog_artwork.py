"""Bounded Steam artwork delivery, including landscape fallbacks and custom-art guards."""
import asyncio
import hashlib
import time

from ..core.steam_artwork_presence import steam_artwork_file, steam_artwork_present
from ..core.steam_capsule import steam_capsule_candidate, steam_hero_candidate, steam_logo_candidate, store_capsule_candidate
from ..core.image_shape import is_landscape_file, narrow_hero_file, off_ratio_cover_file, unfit_hero_file
from ..core.redaction import redact_text
from ..core.i18n import tr

ARTWORK_BUDGET_S = 20.0


async def serve_catalog_artwork(app, entry, kind, known_key, only_missing, account_id, resolve, app_id=0):
    deadline = time.monotonic()+ARTWORK_BUDGET_S
    # The shortcut that receives the picture: the entry's own, or another one given by the frontend (a launcher
    # association wearing its base game's pictures). Only a non-Steam shortcut's id is taken.
    target = app_id if type(app_id) is int and 0x80000000 <= app_id <= 0xffffffff else entry.get('steam_appid')
    upgrade = False   # the slot holds a fitting picture Steam's own would beat: only Steam's own replaces it
    if only_missing is True:
        present = await asyncio.to_thread(steam_artwork_present, app.home, target, kind, account_id)
        if present is None:
            return {'ok': False, 'error': tr('Profil Steam indisponible pour vérifier les illustrations', 'Steam profile unavailable to check the artwork'), 'deferred': True}
        if present:
            upgrade = await asyncio.to_thread(_official_beats, app, entry, target, kind, account_id)
            if not upgrade:
                return {'ok': True, 'unchanged': True, 'kind': kind, 'preserved_existing': True}
        # A persisted signature does not prove Steam still has the corresponding file.
        known_key = ''
    # A hero without a fitting wide picture is the cover framed in the hero's band, never a stretched portrait.
    kinds = ['header', 'hero', 'cover'] if kind == 'header' else ['cover', 'header', 'hero'] if kind == 'cover' else ['hero', 'cover'] if kind == 'hero' else [kind]
    try:
        urls, state, provider = await asyncio.wait_for(resolve(app, entry, kinds), timeout=max(.001, deadline-time.monotonic()))
    except asyncio.TimeoutError:
        await asyncio.to_thread(app.logs.add, 'warning', f'[steam-artwork] timeout catalog={entry["id"]!r} kind={kind!r}')
        return {'ok': False, 'error': 'Artwork timeout', 'media_state': 'none'}
    recent_failure, attempted = False, False
    candidates = [(k, str(urls.get(k) or ''), urls.metadata.get(k) or {}) for k in kinds]
    capsule = steam_capsule_candidate(entry) if kind == 'header' else None
    if kind == 'cover':
        try:capsule = await asyncio.wait_for(asyncio.to_thread(store_capsule_candidate, app, entry), timeout=max(.001, min(6, deadline-time.monotonic())))
        except Exception:capsule = None
    # Steam's own wide background and logo come first when the Steam game is sure: a source's « hero » was at times a
    # portrait, a screen of the game or the store's blurred background.
    if kind == 'hero': capsule = steam_hero_candidate(entry)
    if kind == 'logo': capsule = steam_logo_candidate(entry)
    if capsule:
        candidates = [capsule]+[row for row in candidates if row[1] != capsule[1]]
    if upgrade:
        candidates = [capsule] if capsule and capsule[2].get('provider') == 'Steam' else []
    for source_kind, url, meta in candidates:
        if not url:
            continue
        meta = meta if isinstance(meta, dict) else {}
        revision = str(meta.get('revision') or '')
        identity = url+('\0'+revision if revision else '')
        if source_kind != kind:
            identity += '\0artwork-frame-v1:'+kind+':'+source_kind
        key = hashlib.sha256(identity.encode('utf-8', 'ignore')).hexdigest()[:24]
        if known_key and str(known_key) == key:
            return {'ok': True, 'unchanged': True, 'kind': kind, 'asset_key': key, 'media_state': state}
        if getattr(app.artwork, 'recently_failed', lambda _u: False)(url):
            recent_failure = True
            continue
        remaining = deadline-time.monotonic()
        if remaining <= 0:
            break
        attempted = True
        sha = meta.get('content_sha256')
        try:
            cache = await asyncio.wait_for(app.artwork.fetch('catalog-'+str(entry['id']), {source_kind: url},
                allow_webp=True, budget=remaining, **({'revisions': {source_kind: sha}} if sha else {})), timeout=remaining)
        except asyncio.TimeoutError:
            await asyncio.to_thread(app.logs.add, 'warning', f'[steam-artwork] timeout catalog={entry["id"]!r} kind={kind!r}')
            return {'ok': False, 'error': 'Artwork timeout', 'media_state': state}
        except Exception as exc:
            await asyncio.to_thread(app.logs.add, 'warning', f'[steam-artwork] fetch catalog={entry["id"]!r} kind={kind!r}: {redact_text(exc)}')
            continue
        path = cache.get(source_kind)
        if not path or (kind == source_kind == 'hero' and meta.get('manual') is not True and (_screen(url, meta) or await asyncio.to_thread(unfit_hero_file, path))):
            continue
        if upgrade and not await asyncio.to_thread(_fits_better, kind, path):
            continue
        if only_missing is True and not upgrade:
            present = await asyncio.to_thread(steam_artwork_present, app.home, target, kind, account_id)
            if present:
                return {'ok': True, 'unchanged': True, 'kind': kind, 'preserved_existing': True}
            if present is None:
                return {'ok': False, 'error': tr('Profil Steam indisponible pour vérifier les illustrations', 'Steam profile unavailable to check the artwork'), 'deferred': True}
        encoded = await asyncio.to_thread(app.artwork.encode, path)
        if not encoded.get('ok'):
            continue
        encoded.update(kind=kind, asset_key=key, media_service=bool(provider), media_provider=provider,
                       media_state=state, artwork_meta=meta)
        if source_kind != kind:
            encoded['source_kind'] = source_kind
        elif kind == 'cover' and await asyncio.to_thread(is_landscape_file, path):   # A header declared as a cover is framed
            encoded['source_kind'] = 'header'; encoded['asset_key'] = hashlib.sha256((identity+'\0artwork-frame-v1:cover:header').encode('utf-8', 'ignore')).hexdigest()[:24]
        return encoded
    if upgrade:   # Steam has nothing better: the picture in place stays
        return {'ok': True, 'unchanged': True, 'kind': kind, 'preserved_existing': True}
    error = tr('Image indisponible (échec récent)', 'Image unavailable (recent failure)') if recent_failure and not attempted else 'Artwork download failed'
    return {'ok': False, 'error': error if any(row[1] for row in candidates) else 'Artwork unavailable', 'media_state': state}


def _screen(url, meta):
    """A screen of the game is not a background: IGDB names its screenshots « sc… », artworks « ar… »."""
    name = str(url or '').rsplit('/', 1)[-1]
    return str(meta.get('catalogRole') or '').lower() in ('screenshot', 'screen') or ('images.igdb.com/' in str(url) and name.startswith('sc'))


def _official_beats(app, entry, target, kind, account_id):
    """A fitting picture in place that Steam's own beats: a 16:9 hero Steam crops in its band, a 3:4 box in the 2:3
    slot — when the Steam game is sure. Its replacement is Steam's picture only, never another source's."""
    if kind not in ('hero', 'cover'): return False
    path = steam_artwork_file(app.home, target, kind, account_id)
    if path is None: return False
    if kind == 'hero': return steam_hero_candidate(entry) is not None and narrow_hero_file(path)
    return off_ratio_cover_file(path) and store_capsule_candidate(app, entry) is not None


def _fits_better(kind, path):
    return not narrow_hero_file(path) and not unfit_hero_file(path) if kind == 'hero' else not off_ratio_cover_file(path) and not is_landscape_file(path)


STEAM_APP_KINDS = {'cover': 'library_600x900_2x.jpg', 'hero': 'library_hero.jpg', 'logo': 'logo.png', 'header': 'header.jpg'}


async def serve_steam_app_artwork(app, store_appid, kind):
    """One official picture of a Steam game (a standalone client's content is that same game): the hero falls back on
    the cover framed in its band, like a catalogue entry's. Only a Steam game's id is taken."""
    from ..core.artwork_roles import ArtworkProjection
    if type(store_appid) is not int or not 0 < store_appid < 0x80000000 or kind not in STEAM_APP_KINDS:
        return {'ok': False, 'error': 'Artwork kind invalid'}
    base = f'https://steamcdn-a.akamaihd.net/steam/apps/{store_appid}/'
    entry = {'id': f'steam-{store_appid}', 'store_appid': store_appid, 'artwork': {k: base + name for k, name in STEAM_APP_KINDS.items()}}

    async def resolve(_app, _entry, kinds):
        urls = ArtworkProjection(); urls.update({k: entry['artwork'].get(k, '') for k in kinds}); return urls, 'none', ''
    return await serve_catalog_artwork(app, entry, kind, '', False, 0, resolve)
