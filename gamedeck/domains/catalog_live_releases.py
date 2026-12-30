"""Use per-game GSH reads when announced; retain independent legacy providers.

A source that lists a game's releases by its identity is never searched by title for a chooser: such a search needs
its whole feed. Measured on a console with a 51 000-release source: the chooser of a card
that source had no accepted release for — a card from another source, or one whose releases the identity guard all
set aside — answered after the 8 s provider timeout, and the feed went on loading behind it: 55 s of work, the
backend from 130 MB to 1 GB, kept.
"""
import asyncio
from ..providers.gamesourcehub_release_list import release_list, lists_by_identity
from ..providers.gamesourcehub_download_http import StoreDownloadError
from ..core.runtime_metrics import count
from ..providers.manifest import ManifestProvider
from ..providers.gamesourcehub_download_origin import download_endpoint

_ROUTE = '/api/store-downloads/releases/'


def _service(provider):
    """The service a provider downloads from, when it is one that serves releases one by one; else ''."""
    if not isinstance(provider, ManifestProvider):return ''
    endpoint = download_endpoint(provider, '_')
    return endpoint.split(_ROUTE)[0] if _ROUTE in endpoint else ''


async def live_release_rows(app, entry, stored, query):
    rows, handled, unreachable = [], set(), set()
    registry = getattr(getattr(app,'providers',None),'providers',{})
    sem = asyncio.Semaphore(4)
    represented = {str(row.get('provider') or '') for row in stored}
    held = [s for s in (entry.get('sources') or []) if isinstance(s, dict)]
    async def one(pid, provider):
        if getattr(provider, 'enabled', True) is False:return pid, None
        # Releases the guard all set aside still say which game to ask for: the provider is asked by their identity.
        own = str(pid) in represented
        hints = stored if own else [s for s in held if str(s.get('provider') or '') == str(pid)]
        async with sem:
            try:answer = await asyncio.to_thread(release_list, provider, entry, hints)
            except StoreDownloadError:
                if own:raise
                unreachable.add(str(pid));answer = None  # nothing of it was listed: its refusal is not the card's answer
        return pid, answer
    answers = await asyncio.gather(*(one(pid,p) for pid,p in registry.items()),return_exceptions=True)
    for answer in answers:
        if isinstance(answer,BaseException):raise answer
        pid, result = answer
        if result is not None:rows.extend(result);handled.add(str(pid))
    if handled:count('downloads.release_list.providers',len(handled))
    kwargs = {'provider_timeout':8.0,'global_timeout':12.0}
    roots = {_service(registry[pid]) for pid in handled}
    # One authoritative canonical list already covers this service's releases.
    # Keep independent sources and any explicitly stored legacy ownership.
    redundant = {str(pid) for pid,p in registry.items() if str(pid) not in represented and _service(p) and _service(p) in roots}
    count('downloads.release_list.duplicate_feed_skipped',len(redundant))
    # The same for a service nothing was listed from: when it lists by identity, it has nothing more for this card.
    unasked, announced = set(unreachable), {}
    for pid, provider in registry.items():
        root = _service(provider)
        if not root or str(pid) in represented or str(pid) in handled or str(pid) in redundant or getattr(provider,'enabled',True) is False:continue
        if root not in announced:announced[root] = await asyncio.to_thread(lists_by_identity, root)
        if announced[root]:unasked.add(str(pid))
    count('downloads.release_list.feed_search_skipped',len(unasked))
    if handled or redundant or unasked:kwargs['exclude_providers'] = handled|redundant|unasked
    rows = rows + await app.search(query, **kwargs)
    from ..core.release_platform_memory import remember
    await asyncio.to_thread(remember, rows)  # What each release's files are for (see core/update_platform)
    return rows, handled
