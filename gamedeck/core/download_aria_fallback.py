"""Small aria2 -> urllib recovery path for direct HTTP response failures."""
import asyncio
from pathlib import Path


async def retry_http_with_urllib(owner, url, target, did, on_progress, runtime_token, headers=None):
    """Discard aria2 partial state and retry once with GameDeck's verified urllib path. A file the built-in
    engine wrote before a reload, that aria2 refused before writing anything, is kept and continued (download_hold)."""
    from .download_hold import _keep_aria2_prefix, control_path, leftovers, take_back
    kept = await asyncio.to_thread(take_back, target)
    if not kept and control_path(target).exists():
        # The
        # fallback threw away a file aria2 had been writing before the built-in engine looked at it. The unbroken run of
        # complete pieces its control file names is kept, as before_engine does after a reload.
        kept = await asyncio.to_thread(_keep_aria2_prefix, Path(target), control_path(target))
    if not kept:
        for leftover in leftovers(target):
            try:
                await asyncio.to_thread(leftover.unlink, missing_ok=True)
            except OSError:
                pass
    await owner._apatch(did, **({} if kept else {'progress': 0}), progress_indeterminate=True, dlspeed=0, eta=0, transport_fallback='urllib', transport_engine='urllib', diagnostic_stage='fallback-http', fallback_kept_file=kept)
    if headers:
        await asyncio.to_thread(owner._urllib_fetch, url, target, did, on_progress, runtime_token, headers)
    else:
        await asyncio.to_thread(owner._urllib_fetch, url, target, did, on_progress, runtime_token)
