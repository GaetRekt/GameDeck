"""Cancellation-safe shared refresh used by interactive manifest searches."""
import asyncio
from ..core.runtime_metrics import count
from .source_down import named
from .manifest_search_metrics import measured_refresh, resting, wait_for_refresh, settle_refresh

from ..core.gil_friendly import release_owned
from ..core.memory_trim import trim_process_memory


def ensure_refresh_for_search(provider, progress=None):
    task=getattr(provider,'_search_refresh_task',None)
    if task is None or task.done():
        count('manifest.search_refresh.started')
        task=asyncio.create_task(measured_refresh(provider, progress),name=f'gamedeck-manifest-refresh-{provider.id}')
        provider._search_refresh_task=task
        task.add_done_callback(lambda done: settle_refresh(provider, done))
    else:count('manifest.search_refresh.joined')
    return task


async def refresh_for_search(provider, progress=None):
    if resting(provider):raise RuntimeError(provider._search_refresh_diagnostic.get('message') or '')   # said as the failure it was
    return await wait_for_refresh(ensure_refresh_for_search(provider,progress))


def _release_now(doc_box, stale_box):
    keep = []
    doc = doc_box.pop() if doc_box else None
    if isinstance(doc, dict):
        for value in list(doc.values()):
            if isinstance(value, (list, dict)):keep.append(value)
        keep.append(doc)
    doc = None
    stale = stale_box.pop() if stale_box else ()
    for value in stale or ():
        if isinstance(value, tuple):value = value[1] if len(value) == 2 else None   # (key, rows) row cache
        # The previous feed may still be iterated by an in-flight search: copy its
        # references, let the original die (cheap: its rows are still referenced by the
        # copy), then free the rows in slices.
        if isinstance(value, list):keep.append(list(value))
    stale = value = None
    release_owned(*keep)
    trim_process_memory()


async def release_document(doc_box, stale_box):
    """Free a consumed manifest document and the previous feed off the event loop.

    Both arguments are one-element lists the caller hands over (so no reference stays
    in the coroutine frame, which runs on Decky's loop).
    """
    await asyncio.to_thread(_release_now, doc_box, stale_box)


async def prepare_variants(provider):
    """A persisted chooser must initialize its provider, not invent a missing link."""
    if provider._schema is None and not provider._items and not provider._normalized_rows:
        await named(provider, wait_for_refresh(ensure_refresh_for_search(provider)))
    return bool(provider._items or provider._normalized_rows)
