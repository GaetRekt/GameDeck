"""The summary of available updates follows each save of the catalogue."""
import json
from .runtime_metrics import count
from . import catalog_updates_preview as preview


def follow_saves(catalog):
    """After each save of the catalogue document the summary is computed from the rows just written — they are in
    memory — and kept for that file. Asking for it after a write no longer reads the catalogue again (formerly one full
    computation per write). A document that is not the catalogue, or any error, simply forgets the
    summary: the next request computes it as before."""
    store = catalog.store; save = store.save
    def saved(document):
        with store.lock:
            save(document)
            try:
                from .catalog_sessions import settle
                settle(catalog, document)   # session values the file now holds are no longer kept beside it
                from .catalog_found import settle as settle_found
                settle_found(catalog, document)   # nor what sheets found
            except Exception: pass
            catalog._updates_preview = None
            try:
                rows = document.get('games') if isinstance(document, dict) else None
                key = catalog._file_identity()
                if isinstance(rows, list) and key is not None:
                    from .catalog_update_rows import updates_of
                    result = updates_of(rows)
                    if len(json.dumps(result, ensure_ascii=False).encode('utf-8', 'backslashreplace')) <= preview.MAX_BYTES:
                        catalog._updates_preview = {'key': key, 'value': result}
                        count('catalog.updates_followed_save')
            except Exception: catalog._updates_preview = None
    store.save = saved
