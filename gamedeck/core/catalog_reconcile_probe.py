"""Startup consumers need reconciled state, not a discarded copy of every rich row."""
import hashlib
import asyncio
from .atomic_io import json_chunks
from .catalog_index_projection import reduce_index
from .catalog_installs import changes_in_place, difference
from .catalog_sqlite import MISS, INDEX_SCHEMA, _SQLITE_ERROR, file_key
from .runtime_metrics import count, observed


def _library_key(rows):
    digest = hashlib.sha256()
    for chunk in json_chunks(rows):digest.update(chunk.encode('utf-8'))
    return digest.digest()


def _valid_index(catalog, version):
    try:
        if catalog._index_fresh() != version:return False
        with catalog._index_connect() as con:
            con.execute('BEGIN')
            meta = dict(con.execute("select key,value from meta where key in ('file_key','schema')"))
            return meta.get('file_key') == version and meta.get('schema') == INDEX_SCHEMA and file_key(catalog.store.path) == version
    except (OSError, _SQLITE_ERROR):return False


@observed('catalog.reconcile_presence', memory=True)
def reconcile_presence(catalog):
    # Compatibility doubles and old catalogs keep the established return path.
    if not callable(getattr(catalog, '_index_fresh', None)) or not getattr(catalog, 'store', None):
        return catalog.reconcile_all()
    with catalog.store.lock:
        stop = getattr(catalog, 'cancel_event', None)
        if stop is not None and stop.is_set():raise asyncio.CancelledError('Reconciliation stopped')
        catalog._last_reconcile_probe = {'reason':'scan', 'changed_rows':0, 'fields':[]}
        library = catalog.library.list();library_key = _library_key(library)
        version = catalog._index_fresh()
        saved = getattr(catalog, '_startup_reconcile_snapshot', None)
        if version and saved == (version, library_key) and _valid_index(catalog, version) and library_key == _library_key(catalog.library.list()):
            catalog._last_reconcile_probe['reason'] = 'unchanged-cache'
            count('catalog.reconcile_presence_cache_hit')
            return {'ok':True, 'unchanged':True, 'cached':True}
        catalog._startup_reconcile_snapshot = None
        find = catalog._library_lookup(library)
        state = {'changed':False, 'rows':0};changes = {}
        def accept(state, row):
            before = catalog._install_state(row)
            trial = dict(row)
            catalog._apply_installed(trial, find(row.get('id'), row.get('sources') or []))
            after = catalog._install_state(trial)
            if before != after:
                changes[str(row.get('id') or '')] = difference(row, trial)
                catalog._last_reconcile_probe['changed_rows'] += 1
                catalog._last_reconcile_probe['fields'] = sorted(set(catalog._last_reconcile_probe['fields']) | {k for k,a,b in zip(catalog._INSTALL_STATE_KEYS,before,after) if a != b})
            state['changed'] |= before != after
            state['rows'] += 1
        # Compare persisted fields, before artwork/update projections can hide a change.
        # Only the games that can differ are read — the ones the index lists as anything else than « not
        # installed » and the ones the library points to. Without those lists, every game is read, as before.
        from .catalog_presence_index import games_to_compare
        compact = games_to_compare(catalog, library)
        if compact is MISS:indexed = reduce_index(catalog, state, accept, project=False)
        else:
            for row in compact[1]:accept(state, row)
            state['rows'] = compact[2];indexed = (compact[0], state)
        if indexed is not MISS and not state['changed'] and library_key == _library_key(catalog.library.list()):
            catalog._last_reconcile_probe['reason'] = 'unchanged-index';catalog._startup_reconcile_snapshot = (indexed[0], library_key)
            return {'ok':True, 'unchanged':True, 'rows':state['rows'], 'cached':False}
        done = changes_in_place(catalog, changes) if indexed is not MISS and state['changed'] else None
        if done:   # Their rows of the index ('carried'), or the index built again ('moved') — not the catalogue file
            catalog._last_reconcile_probe['reason'] = 'changed-in-place' if done == 'carried' else 'changed-index-rebuilt'
            return {'ok':True, 'unchanged':False, 'rows':state['rows'], 'in_place':len(changes) if done == 'carried' else 0}
        catalog._last_reconcile_probe['reason'] = 'index-unavailable' if indexed is MISS else 'changed-state' if state['changed'] else 'library-changed'
        # `reconcile_all` corrects what the service keeps of the catalogue; its file is not written
        return {'ok':True, 'unchanged':False, 'rows':len(catalog.reconcile_all()), 'fallback':True}
