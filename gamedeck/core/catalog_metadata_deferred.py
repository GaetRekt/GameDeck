"""Metadata found when a game's sheet is opened is written with what follows, not at once.

Opening the sheet of a game the catalogue has no genres or description for asks the source service, then the
metadata services, and writes what they answer. Writing one game's metadata is writing the catalogue: on the test
console (15 940 games, 156 MB) 4.9 s for the write — the whole file read, then written — and 5.4 s to rebuild its
index behind it, the backend at 830 MB meanwhile and every other request waiting its turn. Once per sheet opened
for the first time.

What is found is now kept, and shown at once: whoever reads that game gets it. It is written with what the next
sheets bring, when no sheet brought anything for a while — and not while a game runs. Nothing is lost that cannot
be found again: after a restart before the write, the same question is asked at the next visit and answered from
the services' own caches.

Nor while pages are being turned: 45 s after a sheet, its reader is often on the next page, and that page
waited 1 to 1.5 s behind the write. `catalog.deferred_metadata_idle`, when the plugin sets it, tells how long ago a
page was last turned; the write waits for `IDLE_S` without one, and no longer than `HELD_S` after the first sheet.
"""
import threading
import time

from .catalog_common import _jcopy
from .runtime_metrics import count, span

QUIET_S = 45.0     # written when no sheet brought anything for this long
LATEST_S = 300.0   # and no later than this after the first one
BUSY_S = 60.0      # looked at again after this long while a game runs
IDLE_S = 20.0      # not while a page was turned less than this long ago
HELD_S = 900.0     # which holds it no longer than this after the first one
MOST = 48          # nor with more games than this waiting


def _state(catalog):
    state = catalog.__dict__.get('_deferred_metadata')
    if state is None:
        state = catalog.__dict__.setdefault('_deferred_metadata', {'lock': threading.Lock(), 'patches': {}, 'writing': {}, 'first': 0.0, 'timer': None})
    return state


def _start(delay, fn):
    timer = threading.Timer(delay, fn)
    timer.daemon = True
    timer.name = 'gamedeck-metadata-write'
    timer.start()
    return timer


def _plan(catalog, state, delay):
    """Caller holds the state's lock."""
    if state['timer'] is not None:state['timer'].cancel()
    state['timer'] = (getattr(catalog, 'deferred_metadata_timer', None) or _start)(delay, lambda: flush_deferred_metadata(catalog))


def _browsed(catalog, state, now):
    """Seconds the write should still wait because pages are being turned; 0 when it should not. Caller holds the
    state's lock."""
    idle, left = getattr(catalog, 'deferred_metadata_idle', None), HELD_S - (now - state['first'])
    if not callable(idle) or left <= 0:return 0.0
    try:since = idle()
    except Exception:return 0.0
    if not isinstance(since, (int, float)) or isinstance(since, bool) or not 0 <= since < IDLE_S:return 0.0
    return max(1.0, min(IDLE_S - since, left))


def defer_metadata(catalog, catalog_id, patch):
    """Keep a patch `apply_metadata_batch` would have written at once, and plan the write."""
    state = _state(catalog)
    with state['lock']:
        state['patches'].setdefault(str(catalog_id), []).append(_jcopy(dict(patch or {})))
        now = time.monotonic()
        if not state['first']:state['first'] = now
        late = LATEST_S - (now - state['first'])
        _plan(catalog, state, 0.0 if len(state['patches']) >= MOST else max(0.0, min(QUIET_S, late)))
    count('catalog.metadata_deferred')
    return {'ok': True, 'deferred': True}


def deferred_metadata(catalog):
    """How many games wait for their metadata to be written."""
    state = catalog.__dict__.get('_deferred_metadata')
    if not state:return 0
    with state['lock']:return len(state['patches'])


def deferred_state(catalog):
    """For the diagnostic report — counts and seconds only: how many games wait, since when, what last put the write
    off (`game`, `pages`) and how many times; `beside`: what is kept beside the catalogue (`catalog_found`)."""
    from .catalog_found import found_state      # And what was written beside the catalogue, not to it
    state = getattr(catalog, '__dict__', {}).get('_deferred_metadata')
    if not state:return {'games': 0, 'beside': found_state(catalog)}
    with state['lock']:
        return {'games': len(state['patches']), 'first_s_ago': round(time.monotonic() - state['first'], 1) if state['first'] else None,
                'held_by': state.get('held_by', ''), 'held': state.get('held', 0), 'beside': found_state(catalog)}


def deferred_for(catalog, catalog_id):
    """What waits to be written for a game, or is being written. To be asked *before* the game is read: a write
    that ends between the two leaves the reader with the game as it was and nothing to add to it."""
    state = catalog.__dict__.get('_deferred_metadata')
    if not state or not (state['patches'] or state['writing']):return ()
    key = str(catalog_id or '')
    with state['lock']:return _jcopy([*state['writing'].get(key, []), *state['patches'].get(key, [])])


def with_deferred(catalog, row, patches):
    """A game as it will be once `patches` are written — for whoever reads it meanwhile. Applying a patch that is
    already written changes nothing."""
    if not patches or not isinstance(row, dict):return row
    for patch in patches:catalog._apply_metadata_patch(row, patch)
    return catalog._project_catalog_artwork(row)


def flush_deferred_metadata(catalog, force=False):
    """Write what waits, in one write. Put off while a game runs or pages are being turned, unless `force`."""
    state = _state(catalog)
    busy = getattr(catalog, 'deferred_metadata_busy', None)
    with state['lock']:
        if not state['patches']:
            state['timer'] = None
            return {'ok': True, 'updated': 0}
        try:held = bool(not force and callable(busy) and busy())
        except Exception:held = False
        wait = 0.0 if force or held else _browsed(catalog, state, time.monotonic())
        if held or wait:
            state['held_by'], state['held'] = ('game' if held else 'pages'), state.get('held', 0) + 1
            _plan(catalog, state, BUSY_S if held else wait)
            return {'ok': True, 'updated': 0, 'held': True, **({} if held else {'browsing': True})}
        patches, state['patches'], state['first'], state['held_by'] = state['patches'], {}, 0.0, ''
        state['writing'] = patches
        if state['timer'] is not None:state['timer'].cancel()
        state['timer'] = None
    try:
        # What only describes a game is kept beside the catalogue (catalog_found); the rest is written to it.
        from .catalog_found import beside
        with span('catalog.metadata_write', memory=True):kept = beside(catalog, patches)   # the same measure as the write it replaces
        return kept if kept is not None else catalog.apply_metadata_batch(patches)
    except Exception as exc:
        # The plugin is stopping, or the catalogue cannot be written now: what was found is asked for again at the
        # next visit of these sheets.
        try:catalog.logs.add('warning', f'métadonnées en attente non écrites ({len(patches)} jeu(x)) : {type(exc).__name__}')
        except Exception:pass
        return {'ok': False, 'updated': 0, 'error': type(exc).__name__}
    finally:
        with state['lock']:state['writing'] = {}
