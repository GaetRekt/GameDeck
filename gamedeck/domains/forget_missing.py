"""« Retirer de la liste »: a game of the library whose folder was removed by hand leaves the library, and goes back among the games
to install. Nothing is deleted on the disk — not even what an uninstallation cleans — and the files are looked for again first: a
folder that is back, or a drive that is not plugged in, keeps its game."""
from ..core.i18n import tr
from ..core.installation_presence import installation_presence
from .install_request_guard import note_uninstalled


def forget_missing_game(app, game_id):
    game = app.library.get(game_id)
    if not game:
        return {'ok': True, 'already': True}
    state = installation_presence(game, home=app.library.home)
    if state['installation_state'] != 'missing':
        app.library.merge(game_id, state)
        return {'ok': False, 'present': True, 'error': tr('Disque débranché : le jeu reste dans la liste', 'Drive disconnected: the game stays in the list')
                if state['installation_state'] == 'offline' else tr('Les fichiers du jeu sont là : le jeu reste dans la liste', 'The game’s files are there: the game stays in the list')}
    linked, cid = bool(game.get('adopted_shortcut') or game.get('steam_native_link')), str(game.get('catalog_id') or '')
    app.library.remove(game_id)
    if cid:
        if linked:
            app.catalog.detach_adopted(cid)
        else:
            note_uninstalled(app, cid)
            entry = app.catalog.mark_uninstalled(cid)
            if entry:
                app.steam.catalog_stage(entry, None)
    from ..core.community_orphans import mark_game_removed
    mark_game_removed(app, game_id)
    app.history.add('forget', catalog_id=cid, game_id=game_id, title=game.get('title') or game_id, detail='Fichiers introuvables : retiré de la liste, rien n’est supprimé')
    return {'ok': True, 'catalog_id': cid, 'kept_steam_appid': game.get('steam_appid') if linked else None}
