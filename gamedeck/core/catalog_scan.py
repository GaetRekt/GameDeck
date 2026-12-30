"""One-row diagnostic reduction; never populate/copy the full catalogue cache."""
import asyncio
from pathlib import Path

from .json_stream import DROP, load_json_file
from .runtime_metrics import count, observed


@observed('catalog.diagnostic_scan')
def visit_catalog_rows(catalog, visit, include_stale=True):
    path = getattr(getattr(catalog, 'store', None), 'path', None)
    stop = getattr(catalog, 'cancel_event', None)
    project = getattr(catalog, '_project_catalog_artwork', None)
    seen = 0
    if stop is not None and stop.is_set():
        raise asyncio.CancelledError('Catalogue diagnostic stopped')

    def accept(row):
        nonlocal seen
        if stop is not None and stop.is_set():
            raise asyncio.CancelledError('Catalogue diagnostic stopped')
        if not isinstance(row, dict) or (not include_stale and row.get('stale')):
            return
        if callable(project):
            project(row)  # Owned streamed row: preserve official artwork read projection.
        visit(row)
        seen += 1

    if path is not None and Path(path).is_file():
        def element(key, value, _text, _doc):
            if key == 'games':
                accept(value)
            return DROP
        load_json_file(path, element_hook=element)
    else:
        # Compatibility for in-memory catalogues and first-run empty stores.
        for row in (catalog.list() if include_stale else catalog.list(False)) or []:
            accept(row)
    count('catalog.diagnostic_rows', seen)
    return seen
