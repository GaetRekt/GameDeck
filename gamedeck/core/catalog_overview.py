"""Identity-bound small preview; retaining it must not retain the full parse."""
import copy
import json
import threading
from .catalog_sqlite import MISS
from .runtime_metrics import count


MAX_ROWS = 200
MAX_BYTES = 2*1024*1024
_LOCK = threading.Lock()


def _by_pages(catalog, key, state, accept):
    """True when the index gave every compact row."""
    if key is None or getattr(catalog, '_indexed_light', None):return False   # Held already: nothing to read
    from .catalog_light_pages import each_page
    for page in each_page(catalog, '-'.join(str(part) for part in key), project=None):
        if page is MISS:return False
        for g in page[1]:accept(state, g)
    return True


def _kept(catalog, n):
    """The preview kept for the catalogue file as it is now, or None."""
    key, saved = catalog._file_identity(), getattr(catalog, '_overview_preview', None)
    if key is None or not saved or saved['key'] != key:return None
    count('catalog.overview_cache_hit')
    result = copy.deepcopy(saved['value'])
    result['rows'] = result['rows'][:n]
    return result


def overview(catalog, limit=20):
    n = max(0, min(MAX_ROWS, int(limit)))
    # Looked at before the store's lock: a catalogue sync holds it 5 to 10 s while it writes, and the panel waited that
    # long for a preview that was ready.
    kept = _kept(catalog, n)
    if kept is not None:return kept
    with getattr(getattr(catalog, 'store', None), 'lock', _LOCK):
        kept = _kept(catalog, n)
        if kept is not None:return kept
        key = catalog._file_identity()
        def accept(state, g):
            if g.get('stale'):return
            state['count'] += 1
            state['providers'].update(str(s['provider']) for s in g.get('sources') or [] if s.get('provider'))
            if len(state['rows']) < MAX_ROWS:
                state['rows'].append({'id':g.get('id'), 'title':g.get('title'), 'installed':bool(g.get('installed')), 'update_available':bool(g.get('update_available')),
                    'steam_appid':g.get('steam_appid'), 'sources':[{'provider':s.get('provider')} for s in g.get('sources') or []]})
        state = {'ok':True,'count':0,'providers':set(),'rows':[]}
        # Every field kept here is in the compact rows — the ones the interface asks for after each start,
        # already in memory then. The overview read every game in full for them (1.9 s for 16 000 games on the test
        # console, at the first opening of the panel).
        # Read by pages and let go: 52 700 rows held at once for this preview were 210 MB.
        if not _by_pages(catalog, key, state, accept):
            state.update(count=0, providers=set(), rows=[])
            key, rows = catalog._light_snapshot_locked()
            for g in rows:accept(state, g)
        state['providers'] = sorted(state['providers']);result = state
        if len(json.dumps(result, ensure_ascii=False).encode('utf-8','backslashreplace')) <= MAX_BYTES:
            catalog._overview_preview = {'key':key, 'value':copy.deepcopy(result)}
        else:
            catalog._overview_preview = None
            count('catalog.overview_cache_oversize')
        result['rows'] = result['rows'][:n]
        return result
