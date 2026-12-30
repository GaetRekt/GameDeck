"""Portrait covers for Steam games that Steam itself has none for.

50 of the 194 games of the user's Steam
library — F.E.A.R. 3, Darksiders II, GRID… — have no library capsule at Steam (neither the fixed address nor in the
store's assets); the client shows its stand-in, the header on black. GameDeck's catalogue often has the box cover
(IGDB). For such a game without a custom portrait, that cover is offered; Steam's own capsule always wins, and a
portrait the player chose is never replaced."""
import asyncio

from ..core.image_shape import is_landscape_file
from ..core.steam_artwork_presence import steam_artwork_present
from ..core.i18n import tr


def cover_urls(entry) -> list:
    """The catalogue's covers for a game, Steam's fixed addresses left out (they are what is missing)."""
    if not isinstance(entry, dict): return []
    rows = [entry.get('artwork')] + [s.get('artwork') for s in entry.get('sources') or [] if isinstance(s, dict)]
    out = []
    for art in rows:
        url = str((art or {}).get('cover') or '') if isinstance(art, dict) else ''
        if url.startswith('https://') and '/steam/apps/' not in url and url not in out: out.append(url)
    return out[:4]


async def steam_game_cover(app, app_id, account_id):
    if type(app_id) is not int or not 0 < app_id < 0x80000000: return {'ok': False, 'error': tr('Jeu Steam invalide', 'Invalid Steam game')}
    present = await asyncio.to_thread(steam_artwork_present, app.home, app_id, 'cover', account_id)
    if present is None: return {'ok': False, 'deferred': True}
    if present: return {'ok': True, 'unchanged': True}
    steam = await asyncio.to_thread(app.steam_capsules.covers, [app_id])
    if steam.get(str(app_id)): return {'ok': True, 'steam_has_one': True}
    entry = await asyncio.to_thread(app.catalog.by_store_appid, app_id)
    for url in cover_urls(entry):
        try: cache = await app.artwork.fetch(f'steam-game-{app_id}', {'cover': url}, allow_webp=False, budget=15)
        except Exception: continue
        path = (cache or {}).get('cover')
        if not path or await asyncio.to_thread(is_landscape_file, path): continue
        encoded = await asyncio.to_thread(app.artwork.encode, path)
        if encoded.get('ok') and encoded.get('image_type') in ('jpg', 'png'): return {**encoded, 'source': url}
    return {'ok': False, 'error': tr('Aucune jaquette dans le catalogue', 'No cover in the catalogue')}
