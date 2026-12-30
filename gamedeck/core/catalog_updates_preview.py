"""Small identity-bound update summaries survive release of the rich catalogue."""
import copy
import json
import threading
from .runtime_metrics import count, observed

_LOCK = threading.Lock()
MAX_BYTES = 2 * 1024 * 1024


def _kept(catalog):
    saved = getattr(catalog, '_updates_preview', None)
    return saved if saved and saved['key'] is not None and saved['key'] == catalog._file_identity() else None


@observed('catalog.updates')
def updates_preview(catalog, compute):
    # A summary kept for the file as it is now is given without the catalogue's lock: behind a cold read of the
    # catalogue it waited two seconds for nothing. The pair read here is one object.
    saved = _kept(catalog)
    if saved is None:
        with getattr(getattr(catalog, 'store', None), 'lock', _LOCK):
            saved = _kept(catalog)
            if saved is None: return _compute(catalog, compute)
    count('catalog.updates_cache_hit')
    return copy.deepcopy(saved['value'])


def _compute(catalog, compute):
    key = catalog._file_identity()
    result = compute()
    fits=len(json.dumps(result, ensure_ascii=False).encode('utf-8','backslashreplace')) <= MAX_BYTES
    if key is not None and catalog._file_identity() == key and fits:
        catalog._updates_preview = {'key':key, 'value':copy.deepcopy(result)}
    else:
        catalog._updates_preview = None
        if not fits:count('catalog.updates_cache_oversize')
    return result
