"""Install-state writes reuse only the document whose exact generation was committed."""
from .catalog_common import _jcopy
from .runtime_metrics import span

def persist_install_snapshot(catalog,document,found,game):
    with span('catalog.snapshot_save', memory=True):
        catalog.store.save(document)
    if game and game.get('steam_appid'):   # The Steam AppID just written is the value, whatever was kept beside for it
        from .catalog_found import forget;forget(catalog,[found.get('id')])
    # Cache projection and a reentrant restage hook may both modify their own views.
    # Neither may alias the API result or the snapshot kept by existing readers.
    result=_jcopy(found)
    seeded=catalog._seed_read_cache(document)
    catalog._last_install_snapshot={'seeded':bool(seeded),'generation_current':getattr(catalog.store,'_last_saved_identity',None)==catalog._file_identity()}
    return result
