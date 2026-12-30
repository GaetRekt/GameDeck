"""Every catalogue install request leaves its outcome in GameDeck's log.

A request for We Were Here Forever while GameSourceHub was rebuilding its index
left one line, « install catalog request », and nothing after it; no job, no message seen, and no way to tell a refusal,
a provider answer, a slow source or an exception apart afterwards. The request has some twenty ways out. Each now
writes one line with what it returned (ok, code, job, wait, elapsed) or the exception it raised, redacted.
"""
import asyncio
import time

from .redaction import redact_text


def _job(result):
    job = result.get('job')
    return str(result.get('job_id') or (job.get('id') if isinstance(job, dict) else '') or '')


def outcome_line(catalog_id, result, elapsed_ms):
    if not isinstance(result, dict):
        return f'install catalog outcome: catalog={catalog_id!r} result={type(result).__name__} elapsed_ms={elapsed_ms}'
    error = redact_text(str(result.get('error') or ''))[:200]
    parts = [f'catalog={catalog_id!r}', f'ok={bool(result.get("ok"))}']
    for key in ('code', 'status'):
        if result.get(key):
            parts.append(f'{key}={str(result[key])[:60]!r}')
    if _job(result):
        parts.append(f'job={_job(result)[:80]!r}')
    for key in ('deferred', 'retry_after', 'queued'):
        if result.get(key) not in (None, False, ''):
            parts.append(f'{key}={str(result[key])[:20]}')
    parts.append(f'elapsed_ms={elapsed_ms}')
    if error:
        parts.append(f'error={error!r}')
    return 'install catalog outcome: ' + ' '.join(parts)


async def logged(app, catalog_id, run):
    """Await ``run()`` and log its outcome, or the exception it raised (re-raised unchanged)."""
    started = time.monotonic()
    logs = getattr(app, 'logs', None)
    try:
        result = await run()
    except BaseException as exc:
        if logs:
            ms = int((time.monotonic() - started) * 1000)
            what = 'cancelled' if isinstance(exc, asyncio.CancelledError) else redact_text(f'{type(exc).__name__}: {exc}')[:200]
            try:
                logs.add('error', f'install catalog outcome: catalog={catalog_id!r} raised={what!r} elapsed_ms={ms}')
            except Exception:
                pass
        raise
    if logs:
        line = outcome_line(catalog_id, result, int((time.monotonic() - started) * 1000))
        level = 'info' if isinstance(result, dict) and result.get('ok') else 'warning'
        await asyncio.to_thread(logs.add, level, line)
    return result


__all__ = ['logged', 'outcome_line']
