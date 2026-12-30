"""What writes the catalogue itself for one game, when nothing shorter will do.

An installation, a shortcut, a removal are put in the game's row of the index (`catalog_installs`); a game selected in
the online Store, or a change that finds no index, is a write of the whole file — done by another process when the
catalogue is large (`catalog_apart`).
"""
from .catalog_apart import apart
from .catalog_common import _jcopy, _locked
from .catalog_install_snapshot import persist_install_snapshot
from .catalog_installs import told_installed
from .catalog_metadata_write_cache import retire_for_metadata_write


def bind_in_document(catalog, catalog_id, app_id, *, repair_library=False):
    """The catalogue itself written for it: there was no index to put the binding in."""
    retire_for_metadata_write(catalog)  # Release only our owner before the replacement parse.
    document=catalog._doc();found=None;changed=False
    for game in document['games']:
        if game.get('id')==catalog_id:
            changed=changed or game.get('steam_appid')!=app_id
            game['steam_appid']=app_id;found=game
    if found is None:return {'ok':False,'error':'Catalog entry not found'}
    # Projection may enrich the owned cache. Keep the public raw result independent,
    # and leave snapshots held by readers untouched even when persistence fails.
    result=_jcopy(found)
    if changed:
        catalog.store.save(document)
        from .catalog_found import forget;forget(catalog,[catalog_id])   # what was kept beside for it is no longer the value
        catalog._seed_read_cache(document)
    # A correct catalogue binding can still need to repair a stale library record.
    if repair_library and found.get('installed_game_id'):
        catalog.library.merge(found['installed_game_id'],{'steam_appid':app_id,'catalog_id':catalog_id})
    return {'ok':True,'game':result}


class CatalogDocumentWritesMixin:
    @_locked
    def add_store_selection(self,card,sources,attach=None):
        """A game selected in the online Store, written to the catalogue (`discovery_install_apart`, which checks
        what it was prepared from and registers its source)."""
        from .discovery_selection import put_selection
        doc=self._doc();done=put_selection(self,doc,card,sources,attach)
        if not done.get('conflict') and not done['known']:self.store.save(doc)
        return done

    @apart(lambda catalog_id,_game: [catalog_id])
    @_locked
    def _mark_installed_in_document(self,catalog_id,game):
        """The catalogue itself written for it: there was no index to change the game's row in."""
        says=told_installed(self,catalog_id,game)
        retire_for_metadata_write(self)
        d=self._doc();found=None
        for g in d['games']:
            if g.get('id')==catalog_id:says(g);found=g
        return persist_install_snapshot(self,d,found,game) if found else found

    @apart(lambda catalog_id,*_: [catalog_id])
    @_locked
    def _bind_steam_in_document(self,catalog_id,app_id,repair_library=False):
        return bind_in_document(self,catalog_id,app_id,repair_library=repair_library)
