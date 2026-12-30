"""Pause and resume of a direct download, as the user sees them.

Before, « Pause » existed for torrents only; on a direct download the button was hidden and the request answered
« Pause et reprise ne concernent pas un téléchargement direct ». The setting « mettre les téléchargements en pause
pendant un jeu » therefore let every direct download run during the game.

A held job says ``paused``; its worker ends and its engine keeps the file (see download_hold). Resuming starts a
worker again: volumes already complete are recognised as before, and the volume in progress goes on from what is
written when its server gives the rest.

Three things are kept in order here:

- the mark is set before the engine is stopped, so that the end of the engine is never taken for a lost connection
  (no retry, no other mirror, no failure) — the same rule as for a cancel, see torrent_direct_retry.cancelled;
- the job turns to ``paused`` only if it is still downloading when the patch is written, and the worker confirms
  ``paused`` when it ends: a progress report that crossed the request cannot leave the line on « downloading »;
- the links of the session stay in memory while the job is held. A hoster's link does not outlive a pause: its page
  is asked again when the transfer goes on. After a reload of GameDeck, a job whose link was never written to disk
  says so and is taken up from the game's sheet, with its file.
"""
import time

from .torrent_direct_state import hoster_page
from .i18n import tr

MESSAGE = ''  # The status already says « En pause »: the line under it shows what is kept, not the same words twice.
RUNNING = ('queued', 'downloading')
LOST = 'Lien direct temporaire non persisté — relancer le téléchargement depuis la fiche du jeu.'
STOP_WAIT = 8
FULL = 'Disque plein : le téléchargement est arrêté, son état sera enregistré dès qu’il y aura de la place.'
FULL_EN = 'Disk full: the download is stopped, its state will be saved as soon as there is room.'


def _marks(pipe):
    return pipe.__dict__.setdefault('_holding', set())


def holding(pipe, jid):
    return jid in getattr(pipe, '_holding', ())


def _set(pipe, jid, allowed, **patch):
    """Patch the job only if its status is still one of ``allowed`` when the patch is written."""
    box = {}

    def fn(rows):
        for row in rows:
            if row.get('id') == jid and row.get('status') in allowed:
                row.update(patch)
                box['job'] = dict(row)
    pipe.store.mutate(fn)
    return box.get('job')


def _paused(pipe, jid, allowed, **more):
    return _set(pipe, jid, allowed, status='paused', state='paused', install_message=MESSAGE, dlspeed=0, eta=0,
                hoster_retry_at=0, error='', **more)


def pause(pipe, jid, torrent_pause):
    job = pipe.get(jid, False) or {}
    if job.get('type') != 'direct':
        return torrent_pause(jid)
    if job.get('status') == 'paused':
        return {'ok': True, 'direct': True, 'already': True}
    marks = _marks(pipe)
    marks.add(jid)
    try:
        held = _paused(pipe, jid, RUNNING)
    except OSError:
        # A full disk (Errno 28) refused the state file, and the download went on
        # filling it. The engine is stopped all the same; the line says « En pause » once the state can be written.
        child = str(job.get('current_download_id') or '')
        if child and job.get('status') in RUNNING:
            pipe.installer.downloads.hold(child)
            return {'ok': True, 'direct': True, 'unsaved': True, 'warning': tr(FULL, FULL_EN)}
        marks.discard(jid)
        raise
    if held is None:
        marks.discard(jid)
        return {'ok': False, 'error': tr('Ce téléchargement n’est plus en cours : rien à mettre en pause.', 'This download is no longer running: nothing to pause.')}
    child = str(held.get('current_download_id') or '')
    if child:
        pipe.installer.downloads.hold(child)
    return {'ok': True, 'direct': True}


def started_while_held(pipe, jid, did):
    """A volume whose download began while the job was being held is held at once. True when it was."""
    if not holding(pipe, jid):
        return False
    pipe.installer.downloads.hold(did)
    return True


def settle(pipe, jid):
    """The worker of ``jid`` ends. A held job says so and keeps the links of this session; any other forgets them."""
    marks = _marks(pipe)
    if jid in marks:
        # What its engine had received stays on the line while it is held: « 150 Mo / 931 Mo » instead of nothing.
        child = pipe.installer.downloads.get(str((pipe.get(jid, False) or {}).get('current_download_id') or '')) or {}
        kept = {key: child[key] for key in ('downloaded', 'size')
                if isinstance(child.get(key), int) and not isinstance(child.get(key), bool) and child[key] > 0}
        if _paused(pipe, jid, RUNNING + ('paused',), current_download_id='', **kept):
            return True
    forget(pipe, jid)
    return False


def forget(pipe, jid):
    _marks(pipe).discard(jid)
    pipe._direct_runtime_parts.pop(jid, None)


def _fresh_links(pipe, jid):
    parts = pipe._direct_runtime_parts.get(jid)
    if isinstance(parts, list):
        pipe._direct_runtime_parts[jid] = [
            {**{k: v for k, v in part.items() if k != '_hoster_resume'}, 'url': '', 'mirrors': []}
            if isinstance(part, dict) and hoster_page(part) else part for part in parts]


def resume(pipe, jid, torrent_resume):
    job = pipe.get(jid, False) or {}
    if job.get('type') != 'direct':
        return torrent_resume(jid)
    if job.get('status') in RUNNING:
        return {'ok': True, 'direct': True, 'already': True}
    if job.get('status') != 'paused':
        return {'ok': False, 'error': tr('Ce téléchargement n’est pas en pause.', 'This download is not paused.')}
    with pipe._direct_lock:
        worker = pipe._direct_threads.get(jid)
    if worker is not None and worker.is_alive():
        worker.join(STOP_WAIT)  # Its engine is leaving: the file is taken up once it is closed.
        if worker.is_alive():
            return {'ok': False, 'error': tr('La mise en pause se termine — réessayer dans un instant.', 'Pausing is ending — try again in a moment.')}
    if job.get('direct_resume_requires_source') and jid not in pipe._direct_runtime_parts:
        _set(pipe, jid, ('paused',), status='error', state='error', error=LOST, install_message='')
        forget(pipe, jid)
        return {'ok': False, 'error': LOST}
    _marks(pipe).discard(jid)
    _fresh_links(pipe, jid)
    if _set(pipe, jid, ('paused',), status='queued', state='queued', install_message=tr('Reprise du téléchargement…', 'Resuming the download…'),
            error='', last_progress_at=int(time.time())) is None:
        return {'ok': False, 'error': tr('Ce téléchargement n’est plus en pause.', 'This download is no longer paused.')}
    pipe._start_direct_worker(jid)
    return {'ok': True, 'direct': True}


__all__ = ['LOST', 'MESSAGE', 'forget', 'holding', 'pause', 'resume', 'settle', 'started_while_held']
