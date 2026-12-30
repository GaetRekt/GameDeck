"""A trial run on the console, as GameDeck knows it.

An installation started with ``{'trial': True}`` (``install_local_file``) is a trial run, never the user's: its line says
``trial`` (the interface never announces it, never makes it a Steam shortcut: src/core/trialRun.ts), and ``trial_memory_max``
lowers the MemoryMax of its units for its first try only (install_scope.set_trial_ceiling), to provoke the lack of memory on
purpose. Cancelled with its files, its line goes: nothing of the trial stays in the user's transfers."""
from __future__ import annotations


def mark_trial(job, options):
    """Marks a new job made from ``options`` as a trial run (and lowers its first try's memory when asked)."""
    if not isinstance(options, dict) or options.get('trial') is not True:
        return job
    job['trial'] = True
    if options.get('trial_memory_max') is not None:
        from .install_scope import set_trial_ceiling
        lowered = set_trial_ceiling(job['id'], options.get('trial_memory_max'))
        if lowered:
            job['trial_memory_max'] = lowered
    return job


def forget_cancelled_trial(pipeline, jid, job, delete_files):
    """After a cancel: the line of a trial cancelled with its files is removed; None for any other line."""
    if not (isinstance(job, dict) and job.get('trial') is True and delete_files):
        return None
    pipeline.store.mutate(lambda rows: rows.__setitem__(slice(None), [r for r in rows if not (isinstance(r, dict) and r.get('id') == jid)]))
    return {'ok': True, 'forgotten': True}


__all__ = ['forget_cancelled_trial', 'mark_trial']
