"""Persist only changed Steam bindings and reuse the exact saved catalogue snapshot."""


def set_steam_binding(catalog, catalog_id, app_id, *, repair_library=False):
    # The public setters own store -> commit locks and the shutdown guard.
    # The binding of one game is kept beside the catalogue and put in its row of the index — the catalogue is
    # not written for it (5 s, then its index built again, at the end of every first installation).
    from .catalog_installs import change_in_place
    def bound(game):
        if game.get('steam_appid')!=app_id:game['steam_appid']=app_id
    done=change_in_place(catalog,catalog_id,bound)
    if done is not None:
        if repair_library and done.get('installed_game_id'):catalog.library.merge(done['installed_game_id'],{'steam_appid':app_id,'catalog_id':catalog_id})
        return {'ok':True,'game':done}
    return catalog._bind_steam_in_document(catalog_id,app_id,repair_library)
