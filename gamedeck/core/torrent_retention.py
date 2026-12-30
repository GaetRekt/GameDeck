"""Retention of finished transfer jobs.

Installed/cancelled jobs used to stay in torrent-jobs.json forever: every poll, list,
recovery pass and diagnostic copied a store that only grew with each installed game.
Finished jobs are now archived when older than ``MAX_AGE_DAYS`` or beyond the
``KEEP_LAST`` most recent ones. Never touched: active jobs, errors (the user may retry)
and torrents that may still be seeding in qBittorrent.
"""
import time

from .torrent_shared import TERMINAL_STATES

MAX_AGE_DAYS = 30
KEEP_LAST = 50


def _finished_at(job):
    values = []
    for key in ('completed_at', 'created_at', 'last_progress_at', 'install_started_at', 'last_install_at'):
        try:
            values.append(max(0, int(float(job.get(key) or 0))))
        except (TypeError, ValueError, OverflowError):
            values.append(0)
    return max(values or [0])


def prune_finished_jobs(pipe, now=None, max_age_days=MAX_AGE_DAYS, keep_last=KEEP_LAST):
    now = int(now if now is not None else time.time())
    try:
        seeding = bool(pipe._keep_seeding())
    except Exception:
        seeding = True                                    # unknown → assume it may seed
    removed = []

    def mut(rows):
        finished = [r for r in rows if r.get('status') in TERMINAL_STATES
                    and not (r.get('type') == 'torrent' and r.get('hash') and seeding and r.get('status') == 'installed')]
        finished.sort(key=_finished_at, reverse=True)
        cutoff = now - max_age_days * 86400
        drop = {id(r) for i, r in enumerate(finished) if i >= keep_last or _finished_at(r) < cutoff}
        if not drop:
            return
        removed.extend(str(r.get('id') or '') for r in rows if id(r) in drop)
        rows[:] = [r for r in rows if id(r) not in drop]

    pipe.store.mutate(mut)
    drop_trace = getattr(pipe, 'drop_install_trace', None)
    for jid in removed:
        if callable(drop_trace):
            drop_trace(jid)
    if removed:
        log = getattr(pipe, '_log', None)
        if callable(log):
            log('info', f'transferts terminés archivés : {len(removed)} (> {max_age_days} j ou au-delà des {keep_last} derniers)')
    return removed
