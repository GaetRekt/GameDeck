"""A cancelled transfer gives back its download folder, once nothing writes in it any more.

``TorrentStaging`` held 29 GB, among them transfers marked « Annulé » that still kept their files — one complete, 8 GB.
The cancel removed the folder at once, right after asking qBittorrent to let it go: a removal that failed made the
whole cancel fail, and an unpacking still running in GameDeck's own process could write
the folder again after it was gone.

A cancel that asks for the files now marks its transfer (``staging_release``) and gives the folder back in this order:

- only the transfer's own folder: a real folder directly below the staging folder, named by the transfer, its links
  never followed; never a folder another transfer still acts on, nor one that holds a game of the library;
- only once nothing writes there: qBittorrent no longer lists the torrent, no step of GameDeck works on the transfer,
  and no process holds a file open inside (``/proc/*/fd``);
- otherwise later: again a few seconds, then minutes after the cancel, at the next start of GameDeck and at the
  readings of the transfers, until the folder is gone or no longer this transfer's to remove.

Transfers cancelled before this mark keep their files until the player removes them: they are listed in Stockage ›
« Téléchargements abandonnés » (core/staging_orphans), as they may hold a complete download GameDeck can take again.
"""
from __future__ import annotations

import os
import shutil
import stat
import threading
import time
from pathlib import Path

from .redaction import redact_text

RETRY_AFTER = (5, 30, 120, 600)
SWEEP_EVERY = 60
TIMER = threading.Timer
_sweep_lock = threading.Lock()
_last_sweep = [0.0]


def _folder(pipe, job):
    """The name of the transfer's own folder directly below the staging root, or ''."""
    from .staging_orphans import _folder as below
    raw, root = str((job or {}).get('save_path') or ''), getattr(pipe, 'root', None)
    name = below(root, raw) if raw and root else ''
    return name if name and name == Path(raw).name and '/' not in name else ''


def _open_inside(path):
    """Whether a process holds a file open (or works) inside ``path``. Unreadable processes are skipped."""
    real = os.path.realpath(str(path))
    prefix = real.rstrip('/') + '/'
    try:
        pids = [entry for entry in os.listdir('/proc') if entry.isdigit()]
    except OSError:
        return False
    for pid in pids:
        base = f'/proc/{pid}'
        try:
            links = [os.path.join(base, 'fd', fd) for fd in os.listdir(os.path.join(base, 'fd'))]
        except OSError:
            links = []
        for link in [*links, os.path.join(base, 'cwd')]:
            try:
                target = os.readlink(link)
            except OSError:
                continue
            if target == real or target.startswith(prefix):
                return True
    return False


def _qbit_holds(pipe, name, gone=''):
    """Whether qBittorrent still lists a torrent in that folder. Not running: nothing of it writes there.
    ``gone``: the hash of the transfer's own torrent, whose removal qBittorrent already confirmed at the cancel."""
    from .staging_orphans import _folder as below
    try:
        rows = pipe.qbit.client().info()
    except Exception:
        return False
    for row in rows if isinstance(rows, list) else []:
        if isinstance(row, dict) and gone and str(row.get('hash') or '').casefold() == gone:
            continue
        if isinstance(row, dict) and name in {below(pipe.root, row.get(key)) for key in ('save_path', 'content_path')}:
            return True
    return False


def _held_by_another(pipe, name, jid):
    """Whether a transfer that still acts on the folder, or a game of the library, holds it."""
    from .install_cancel import holds_a_game
    from .staging_orphans import PATHS, _folder as below, _over
    try:
        seeding = bool(pipe._keep_seeding())
    except Exception:
        seeding = True
    for job in pipe.store.load() or []:
        if not isinstance(job, dict) or _over(job, seeding):
            continue   # ended: an installed game's line, a cancelled transfer (this one among them)
        if name in {str(job.get('id') or ''), *(below(pipe.root, job.get(key)) for key in PATHS)}:
            return True
    return bool(holds_a_game(pipe, Path(pipe.root) / name))


def release(pipe, job):
    """Give back the folder of a cancelled ``job``: 'removed', 'gone', 'later' or 'kept' (no longer its to remove)."""
    job = job or {}
    jid = str(job.get('id') or '')
    if not str(job.get('save_path') or ''):
        return 'gone'   # no folder of its own
    name = _folder(pipe, job)
    if not name or name in {'.', '..'}:
        return 'kept'
    root = Path(pipe.root)
    path = root / name
    try:
        info = os.lstat(path)
    except FileNotFoundError:
        return 'gone'
    except OSError:
        return 'later'
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
        return 'kept'   # never followed, never a file
    if os.path.realpath(path) != os.path.join(os.path.realpath(root), name):
        return 'kept'
    if _held_by_another(pipe, name, jid):
        return 'kept'
    gone = str(job.get('hash') or '').casefold() if job.get('qbit_detached') else ''
    if jid in getattr(pipe, '_busy', ()) or _qbit_holds(pipe, name, gone) or _open_inside(path):
        return 'later'
    try:
        shutil.rmtree(path)
    except FileNotFoundError:
        return 'gone'
    except OSError as exc:
        pipe._log('warning', f'staging release {jid}: {redact_text(exc)}')
        return 'later'
    return 'later' if os.path.lexists(path) else 'removed'   # written again meanwhile: once more, later


def settle(pipe, jid):
    """One attempt for the transfer ``jid``, its mark updated. Returns the outcome, or '' when it is not marked."""
    job = pipe.get(jid, False) or {}
    if not job.get('staging_release'):
        return ''
    if job.get('status') != 'cancelled':   # taken up again since (its complete download installed): its files are its own
        pipe._patch(jid, staging_release=False)
        return ''
    outcome = release(pipe, job)
    if outcome in {'removed', 'gone', 'kept'}:
        pipe._patch(jid, staging_release=False, staging_release_at=int(time.time()),
                    **({'payload_cleaned': True, 'content_path': ''} if outcome != 'kept' else {}))
        if outcome == 'removed' and callable(getattr(pipe, '_log', None)):
            pipe._log('info', f"staging rendu après annulation : {str(job.get('title') or jid)[:80]}")
        if outcome != 'kept' and job.get('trial') is True:
            from .trial_run import forget_cancelled_trial
            forget_cancelled_trial(pipe, jid, job, True)   # A trial cancelled with its files leaves no line, once they are gone
    return outcome


def settle_quietly(pipe, jid):
    """``settle`` for the end of a step that worked on the transfer: a failure is logged, never raised."""
    try:
        return settle(pipe, jid)
    except Exception as exc:
        if callable(getattr(pipe, '_log', None)):
            pipe._log('warning', f'staging release {jid}: {redact_text(exc)}')
        return ''


def _again(pipe, jid, rest, timer):
    try:
        if settle(pipe, jid) == 'later' and len(rest) > 1:
            _later(pipe, jid, rest[1:], timer)
    except Exception as exc:
        pipe._log('warning', f'staging release {jid}: {redact_text(exc)}')


def _later(pipe, jid, rest, timer):
    waiting = timer(rest[0], _again, args=(pipe, jid, tuple(rest), timer))
    waiting.daemon = True
    waiting.start()


def after_cancel(pipe, jid):
    """Right after the cancel, then again after each of ``RETRY_AFTER`` while the folder is still in use."""
    outcome = settle(pipe, jid)
    if outcome == 'later' and RETRY_AFTER:
        _later(pipe, jid, tuple(RETRY_AFTER), TIMER)
    return outcome


def on_cancel(pipe, jid, delete_files):
    """What a cancel says of the folder: ``{'staging': 'later'}`` while it waits for its process, ``{}`` otherwise."""
    if not delete_files:
        return {}
    try:
        outcome = after_cancel(pipe, jid)
    except Exception as exc:
        if callable(getattr(pipe, '_log', None)):
            pipe._log('warning', f'staging release {jid}: {redact_text(exc)}')
        outcome = 'later'
    return {'staging': 'later'} if outcome == 'later' else {}


def cancel_answer(pipe, jid, job, delete_files):
    """The answer of a cancel once its line says « Annulé ». A trial cancelled with its files leaves no line — once its
    folder is gone (``settle`` forgets it then)."""
    from .trial_run import forget_cancelled_trial
    released = on_cancel(pipe, jid, delete_files)
    if released and (job or {}).get('trial') is True:
        return {'ok': True, **released}
    return {**(forget_cancelled_trial(pipe, jid, job, delete_files) or {'ok': True}), **released}


def sweep(pipe, force=False, now=None):
    """Every marked transfer once (at start, then at most every ``SWEEP_EVERY`` seconds when the transfers are read)."""
    now = time.time() if now is None else now
    if not force and now - _last_sweep[0] < SWEEP_EVERY:
        return {}
    if not _sweep_lock.acquire(blocking=False):
        return {}
    try:
        _last_sweep[0] = now
        marked = [str(j.get('id') or '') for j in pipe.store.load() or []
                  if isinstance(j, dict) and j.get('staging_release') and j.get('status') == 'cancelled']
        return {jid: settle(pipe, jid) for jid in marked if jid}
    finally:
        _sweep_lock.release()


def sweep_soon(pipe):
    """``sweep`` in a thread of its own: a reading of the transfers never waits for a removal."""
    if pipe is None or time.time() - _last_sweep[0] < SWEEP_EVERY or _sweep_lock.locked():
        return
    try:
        rows = pipe.store.load()
    except Exception:
        return
    if not any(isinstance(j, dict) and j.get('staging_release') and j.get('status') == 'cancelled' for j in rows or []):
        return
    threading.Thread(target=lambda: _safe_sweep(pipe), daemon=True, name='gamedeck-staging-release').start()


def _safe_sweep(pipe):
    try:
        sweep(pipe)
    except Exception as exc:
        pipe._log('warning', f'staging release: {redact_text(exc)}')


__all__ = ['after_cancel', 'cancel_answer', 'on_cancel', 'release', 'settle', 'sweep', 'sweep_soon']
