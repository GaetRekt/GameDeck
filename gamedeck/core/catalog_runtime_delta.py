"""Small in-memory delta helper for the light catalogue projection.

A backend restart simply loses the previous snapshot and falls back to a full projection.
Persistent catalogue formats are unchanged.
"""
from __future__ import annotations

from array import array

from .catalog_common import _jcopy

MIN_ROWS = 200
MAX_CHANGED = 256
MAX_RATIO = 0.05


def _fingerprint(row):
    # Light rows are built field by field in a fixed order: equal rows have equal reprs.
    return hash(repr(row))


def version_for_key(key):
    return '-'.join(str(x) for x in (key or ('nokey',)))


def remember_light_snapshot(owner, cache):
    if not cache or cache.get('light') is None or cache.get('key') is None:
        return
    version = version_for_key(cache.get('key'))
    history = dict(getattr(owner, '_light_history', {}) or {})
    # Keep one fingerprint per row, not a deep copy of every row (a 130k-row copy
    # cost ~200 MiB per kept generation and a GIL-heavy copy on every rebuild).
    # And not the row's identifier either, but its hash, in two flat arrays. The identifier is the very string
    # of the row: 15 940 of them, each in its own corner of the memory a synchronisation had filled, kept that memory
    # from going back to the system once the rows were released (40 to 120 MB measured).
    history[version] = (array('q', (hash(row.get('id')) for row in cache['light'])), array('q', (_fingerprint(row) for row in cache['light'])))
    # Two previous generations are enough for overlapping UI refreshes.
    while len(history) > 2:
        history.pop(next(iter(history)))
    owner._light_history = history


def light_delta(owner, known, current):
    """Return changed rows only when shape/order stayed stable and delta is small.

    Add/remove/reorder falls back to a full snapshot. This keeps the frontend merge
    trivial and makes the optimisation impossible to corrupt catalogue ordering.
    """
    if len(current) < MIN_ROWS or not known:
        return None
    old = (getattr(owner, '_light_history', {}) or {}).get(str(known))
    if not isinstance(old, tuple) or len(old[0]) != len(current):
        return None
    if any(old_id != hash(row.get('id')) for old_id, row in zip(old[0], current)):
        return None
    changed = [row for digest, row in zip(old[1], current) if digest != _fingerprint(row)]
    limit = min(MAX_CHANGED, max(8, int(len(current) * MAX_RATIO)))
    return _jcopy(changed) if len(changed) <= limit else None
