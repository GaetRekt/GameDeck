"""Bounded-memory "Tester / Retester" of remote catalogue URLs.

an earlier version probed a source by materialising the whole JSON document only to count its
entries: a 450 MiB GameSourceHub manifest meant ~2 GiB of Python objects on the Deck for
a number.  The probe now streams the document and keeps only its top-level scalars
(``schema``, ``generatedAt``…); the big arrays are counted element by element and
dropped.  Measured on a 450 MiB / 132 k-release manifest: 19 MiB peak, 3.6 s (desktop).

For a GameSourceHub ``catalog.json`` the published compact ``catalog.index.json`` is
probed first — exactly what the provider refresh uses at runtime — so the controller
RPC answers within its budget even for very large catalogues.
"""
from __future__ import annotations

from ..core.json_stream import DROP
from .gamesourcehub_index import companion_urls, is_index_doc
from .manager_shared import INDEX_PROBE_TIMEOUT

LIST_KEYS = ('games', 'items', 'downloads')


class ItemCounter:
    """``element_hook`` counting the elements of each top-level array, keeping none."""

    def __init__(self):
        self.counts = {}

    def __call__(self, key, value, text, doc):
        self.counts[key] = self.counts.get(key, 0) + 1
        return DROP

    def count(self, doc, key):
        """Elements seen for ``key`` (``None`` = root array) plus any kept by the fetcher."""
        value = doc if key is None else (doc.get(key) if isinstance(doc, dict) else None)
        return self.counts.get(key, 0) + (len(value) if isinstance(value, list) else 0)


def probe_catalog(fetch, url, **kwargs):
    """Return ``(doc, meta, counter)`` with ``doc``'s top-level arrays counted, not kept."""
    index_url, _ = companion_urls(url)
    if index_url != url:
        counter = ItemCounter()
        try:
            doc, meta = fetch(index_url, **{**kwargs, 'timeout': min(int(kwargs.get('timeout') or INDEX_PROBE_TIMEOUT), INDEX_PROBE_TIMEOUT)},
                              element_hook=counter)
            if is_index_doc(doc):
                return doc, {**(meta or {}), 'probed_url': index_url}, counter
        except Exception:
            pass   # optional sibling index: absent (404) or unusable → probe the URL itself
    counter = ItemCounter()
    doc, meta = fetch(url, element_hook=counter, **kwargs)
    return doc, meta or {}, counter


__all__ = ['ItemCounter', 'LIST_KEYS', 'probe_catalog']
