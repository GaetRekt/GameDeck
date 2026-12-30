"""Shared launch policy for the managed local-library RPC."""
from .common import to_thread as _t
from ..core.i18n import tr


async def launch_library_game(app, game_id):
    g = await _t(app.library.get, game_id)
    if not g: return {'ok': False, 'error': 'Not found'}
    if g.get('launch_modes') is not None:
        return {'ok': False, 'requires_steam': True, 'steam_appid': int(g.get('steam_appid') or 0),
                'error': tr('Choisir le mode depuis le raccourci Steam de ce jeu.', 'Choose the mode from this game’s Steam shortcut.')}
    if g.get('adopted_shortcut') or g.get('launch_backend') == 'steam-shortcut':
        return {'ok':False,'requires_steam':True,'steam_appid':int(g.get('steam_appid') or 0),
                'error':tr('Jeu adopté : lancer par le raccourci Steam', 'Adopted game: use the Steam shortcut to launch it')}
    # Keep prerequisite and circuit-breaker policy identical in both play surfaces.
    cid = g.get('catalog_id')
    entry = await _t(app.catalog.get, cid) if cid else None
    if entry and entry.get('installed_game_id') == game_id:
        return await _t(app.launch_catalog, cid)
    return await _t(app.launcher.launch, g)
