"""The installed state of one game brought to what the library says (in the index, in place — the catalogue file is not written)."""
from .catalog_common import _jcopy
from .catalog_metadata_write_cache import retire_for_metadata_write


def absent(catalog,catalog_id):
    """True when the index of the catalogue as it is holds no such game: the file, which it repeats, has none either.
    An index that is not there says nothing (MISS). The home page of the store asks for games the catalogue never had,
    two dozen at a time, and each of them read the whole file (6.6 s and 1.16 GB on a console)."""
    look=getattr(catalog,'index_get',None)
    return callable(look) and look(str(catalog_id)) is None


def reconcile_locked(catalog,catalog_id):
    # The facade owns store -> commit locks and its shutdown guard.
    if absent(catalog,catalog_id):return None
    says=lambda g:catalog._apply_installed(g,catalog._library_for(catalog_id,g.get('sources') or []))
    probe=catalog._unchanged_install_probe(catalog_id,says)
    if probe is not None:return catalog._project_catalog_artwork(probe)
    # The game's row of the index is changed in place; the catalogue file is not the record of this.
    from .catalog_installs import change_in_place
    done=change_in_place(catalog,catalog_id,says)
    if done is not None:return catalog._project_catalog_artwork(done)
    # No index of the catalogue as it is. What the service held is behind the library: the catalogue is read again
    # from its file — a load says what the library says — and there is nothing to write.
    retire_for_metadata_write(catalog)
    found=next((game for game in catalog._read_cache()['rows'] if game.get('id')==catalog_id),None)
    return catalog._project_catalog_artwork(_jcopy(found)) if found is not None else None
