"""A cancelled job goes no further, whatever step it had reached.

The cancel is known from its first instant (torrent_direct_retry.cancelled). The steps that follow the unpacking —
placing the files, registering the game — look at it too: measured on a console, a job cancelled during
its unpacking ended installed; the few seconds between the end of the unpacking and the registration had the same
flaw, closed here.
"""
import contextlib
import functools
import os
import shutil
from pathlib import Path

from .safety import is_within
from .torrent_archive_install import InstallCancelled
from .torrent_direct_retry import cancelled
from .i18n import tr


def stop_if_cancelled(pipeline, job, created=None):
    """Raise InstallCancelled for a cancelled job. `created`: a folder this very job has just created — removed with
    it; never a folder that existed before (a reinstallation over the user's files keeps them).

    A tracked installer that is committing refuses the cancel (« Finalisation en cours ») : for it only a cancel
    that was accepted counts, never one that is still being asked."""
    jid = job['id']
    committing = bool((getattr(pipeline, '_inno_runs', {}).get(jid) or {}).get('committing'))
    if not ((pipeline.get(jid, False) or {}).get('status') == 'cancelled' if committing else cancelled(pipeline, jid)):
        return
    if created is not None and disposable(pipeline, job, created):
        shutil.rmtree(created, ignore_errors=True)
    raise InstallCancelled(tr('Installation annulée', 'Installation cancelled'))


def registration(method):
    """A game being registered can no longer be cancelled: the cancel is refused, never half applied.

    Measured on a console (Fish & Hike): a cancel asked in the seconds the registration takes was
    accepted — files removed, « Annulé » — while the registration went on and left an installed game without files.
    The check and the mark are taken under the install lock, as the cancel's own question is (`ask_cancel`)."""
    @functools.wraps(method)
    def wrapped(self, job, *args, **kwargs):
        marks = self.__dict__.setdefault('_registering', set())
        with getattr(self, '_install_lock', None) or contextlib.nullcontext():
            stop_if_cancelled(self, job)
            marks.add(job['id'])
        try:
            return method(self, job, *args, **kwargs)
        finally:
            marks.discard(job['id'])
    return wrapped


def ask_cancel(pipeline, jid):
    """(the set of jobs being cancelled, None) once this one is in it, or (None, refusal) while its game is being registered."""
    with getattr(pipeline, '_install_lock', None) or contextlib.nullcontext():
        if jid in pipeline.__dict__.get('_registering', ()):
            return None, {'ok': False, 'finalizing': True,
                          'error': tr('Finalisation en cours : le jeu est en train d’être enregistré. Il se désinstalle ensuite depuis sa fiche.', 'Finishing: the game is being registered. It can then be uninstalled from its page.')}
        marks = pipeline.__dict__.setdefault('_cancelling', set())
        marks.add(jid)
        return marks, None


def holds_a_game(pipeline, path, job=None):
    """Whether `path` is, or holds, the folder or the launched file of a game of the library, or is the game `job` updates.

    Every step that removes a folder a job recorded asks this first: an update works in the installed game's own folder,
    which its line then names as its extracted root."""
    path = Path(os.path.realpath(str(path)))
    target = str((job or {}).get('update_target_dir') or '')
    if target and is_within(path, Path(os.path.realpath(target)), allow_equal=True):
        return True   # inside the game being updated: what is there is the game's
    library = getattr(pipeline, 'library', None) or getattr(getattr(pipeline, 'installer', None), 'library', None)
    rows = library.list() if hasattr(library, 'list') else []
    homes = [target] + [row.get(key) for row in rows for key in ('install_dir', 'executable')]
    return any(os.path.isabs(str(home or '')) and is_within(Path(os.path.realpath(str(home))), path, allow_equal=True) for home in homes)


def disposable(pipeline, job, path):
    """Whether a job may remove `path`: a managed folder that is not, and does not hold, an installed game.

    Asked by a cancel, and by the end of an installer the player followed: both removed the job's extracted root,
    the game's own folder for an update — the game, and the saves kept in it."""
    return bool(path) and pipeline.installer._managed(path) and not holds_a_game(pipeline, path, job)


def laid_by(pipeline, job, path, target):
    """Whether `path`, in the updated game's folder, is a file this very update added there (from the list of files its
    earlier step kept): an archive the game already had is the game's, and is never removed once unpacked."""
    try:
        doc = pipeline.update_safety.manifest_info(job.get('update_manifest') or '')
        rel = Path(os.path.realpath(path)).relative_to(os.path.realpath(target)).as_posix()
        return rel in set(doc.get('created') or [])
    except (OSError, ValueError, TypeError, RuntimeError, AttributeError):
        return False
