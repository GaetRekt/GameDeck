"""Measurements for a shared manifest load; cancelling a waiter preserves its peers."""
import asyncio
import time
from ..core.runtime_metrics import count, span
from ..core.i18n import tr


# A search typed letter by letter asked a source that answers 404 once per letter, 117 times in an hour. A failure is tried again at the
# next search, for what passes by itself; after the second in a row, no sooner than after this many seconds.
RETRY_AFTER = (0, 60, 300, 1800)


def resting(provider):
    """Whether the last searches found this source failing, and it is too soon to ask it again. A synchronisation, or a page of one of
    its games, always asks."""
    failures, until = getattr(provider, '_search_failures', (0, 0.0))
    if failures and (getattr(provider, '_search_refresh_diagnostic', None) or {}).get('ok') is not False:
        provider._search_failures = (0, 0.0)   # it answered since, by another way
        return False
    return time.monotonic() < until


async def measured_refresh(provider, progress):
    with span('manifest.search_refresh', memory=True):
        try:
            result = await provider.refresh(progress=progress)
        except Exception as exc:
            text = str(exc).casefold()
            message = (tr('La source ne renvoie pas un catalogue JSON exploitable.', 'The source does not return a usable JSON catalogue.') if 'json invalide' in text or 'invalid json' in text or 'mais illisible' in text or 'but unreadable' in text or 'catalogue illisible' in text or 'unreadable catalogue' in text or 'manifest schema' in text
                       else tr('Actualisation du catalogue indisponible ou délai dépassé.', 'Catalogue refresh unavailable or time limit reached.'))
            provider._search_refresh_diagnostic = {'ok':False, 'message':message,
                'error_type':type(exc).__name__, 'at':int(time.time()),
                'cached_snapshot':getattr(provider, '_schema', None) is not None}
            failures = getattr(provider, '_search_failures', (0, 0.0))[0]
            provider._search_failures = (failures + 1, time.monotonic() + RETRY_AFTER[min(failures, len(RETRY_AFTER) - 1)])
            raise
        provider._search_refresh_diagnostic = {'ok':True, 'at':int(time.time())}
        provider._search_failures = (0, 0.0)
        return result


async def wait_for_refresh(task):
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        count('manifest.search_refresh.waiter_cancelled')
        raise



def settle_refresh(provider, done):
    # Stale-while-revalidate callers may no longer be awaiting this task.
    try:
        done.exception()
    except (asyncio.CancelledError, Exception):
        pass
    if getattr(provider, '_search_refresh_task', None) is done:
        provider._search_refresh_task = None
