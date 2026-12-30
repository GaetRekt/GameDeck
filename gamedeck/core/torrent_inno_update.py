"""An update that comes as an installer is installed aside, then laid over the installed game.

Formerly an update delivered as a FitGirl or DODI setup stopped on « Intervention requise »: the tracked,
silent installation refused any game already installed, and the only way on was the setup's own wizard, run by a
person, writing straight into the game's folder and prefix — no backup, no rollback, nothing of the old version
taken away.

The setup now runs exactly as for a first installation, but in a work folder of its own beside the game, with a
prefix of its own inside it. The installer's sandbox makes everything else read-only: it cannot reach the installed
game, nor the prefix that holds its saves. Once it has ended well, what it placed is laid over the installed game
by the same overlay as any other update: replaced files backed up, the previous version's files that the new one
no longer has taken away, saves, mods and settings kept, rollback possible. A cancel, a failure or a restart at any
moment before that leaves the installed game exactly as it was; the work folder is the only thing removed.
"""
import json
import shutil
from pathlib import Path

from .payload_record import record_fresh
from .safety import is_within, safe_id
from .torrent_inno_paths import MARKER, _create_user_directory, installed_candidates, reserve_destination
from .user_io import safe_atomic_write
from .torrent_qbit_cleanup import cleanup_after_commit
from .i18n import tr

STAGE = '.gamedeck-update-'
_WINDOWS = {'wine', 'proton', 'umu'}


def _installed(pipe, job):
    return pipe.library.get(str(job.get('update_target_game_id') or '')) or {}


def tracked(pipe, job):
    """Whether this job's setup may run by itself: always for a first installation; for an update, when the game
    is one GameDeck installed, in a folder GameDeck manages. Anything else keeps the setup's own wizard."""
    if not job.get('update_mode'):
        return True
    try:
        target, game = pipe._update_target(job), _installed(pipe, job)
    except Exception:
        return False
    return bool(target and game and pipe.installer._managed(target) and not game.get('steam_native_link')
                and not game.get('adopted_external') and game.get('runner') in _WINDOWS)


def install_places(pipe, job, runner):
    """``(folder the setup installs into, its prefix, work folder a cancel may remove)``."""
    if not job.get('update_mode'):
        final = reserve_destination(pipe, job)
        return final, pipe.home / 'Games/GameDeck/Prefixes' / pipe._game_id(job) / runner, final
    if not tracked(pipe, job):
        raise RuntimeError(tr('Mise à jour par installeur : jeu installé hors des dossiers gérés par le Catalogue', 'Update by installer: game installed outside the folders managed by the Catalog'))
    target = pipe._update_target(job)
    work = target.parent / (STAGE + safe_id(job['id']))
    if work.is_symlink() or not pipe.installer._managed(work):
        raise RuntimeError(tr('Dossier de travail de la mise à jour non autorisé', 'Update work folder not allowed'))
    shutil.rmtree(work, ignore_errors=True)  # What an earlier attempt of this very job left: nothing of it is reused.
    if work.exists():
        raise RuntimeError(tr('Dossier de travail de la mise à jour impossible à vider', 'Update work folder cannot be emptied'))
    if shutil.disk_usage(target.parent).free < 512 * 1024 * 1024:
        raise RuntimeError(tr('Espace disque insuffisant pour préparer la mise à jour', 'Not enough space on the disk to prepare the update'))
    _create_user_directory(pipe, work)
    _create_user_directory(pipe, work / 'files')
    # The same mark as a first installation: what follows the setup (its file verification) only acts in a folder that carries it.
    safe_atomic_write(work / 'files' / MARKER, json.dumps({'schema': 1, 'job_id': job['id']}).encode(), mode=0o600, ctx=getattr(pipe, 'user', None))
    return work / 'files', work / 'prefix', work


def commit(pipe, job, chosen, temp, final, cleanup=cleanup_after_commit):
    """A first installation is registered; what it placed is noted, so that a later update can take away what the
    next version no longer has (measured: a game installed by a setup had no such list)."""
    result = pipe._register(job, Path(chosen['path']), temp['runner'], final, temp.get('compat_tool') or '')
    if result.get('ok'):
        record_fresh(pipe, job, final)
        if not pipe._keep_payload(job):
            cleanup(pipe, job)
    return result


def finish_update(pipe, job, temp):
    """The setup ended well in its work folder: lay what it placed over the installed game, then register the new version."""
    jid, files = job['id'], Path(temp['install_dir'])
    work, target, game = files.parent, pipe._update_target(job), _installed(pipe, job)
    if not game or not tracked(pipe, job) or work.name != STAGE + safe_id(jid) or work.parent != target.parent:
        raise RuntimeError(tr('Mise à jour par installeur : cible changée pendant l’installation ; jeu installé non modifié', 'Update by installer: target changed during the installation; installed game unchanged'))
    (files / MARKER).unlink(missing_ok=True)  # The work folder's mark, not the game's.
    if not any(files.iterdir()):
        raise RuntimeError(tr('L’installeur n’a rien placé ; jeu installé non modifié', 'The installer placed nothing; installed game unchanged'))
    pipe._patch(jid, install_stage='apply', install_progress_indeterminate=True, install_progress_source='update-overlay',
                install_message=tr('Installeur terminé · application sur le jeu installé', 'Installer finished · applying to the installed game'))
    pipe._trace_install(jid, 'update-overlay', 'Version installée à part, appliquée sur le jeu installé', source=files, destination=target)
    pipe._apply_update_overlay(job, files, target, 'inno-update', move_source=True)
    shutil.rmtree(work, ignore_errors=True)
    (target / MARKER).unlink(missing_ok=True)  # The first installation's job mark, read as live by SplitDeck
    launcher = Path(str(game.get('executable') or ''))
    if not (launcher.is_file() and is_within(launcher, target)):
        # The new version renamed its program: the one the analysis of the updated folder recommends.
        chosen = installed_candidates(pipe, target, job.get('recipe') or {}, title=job.get('identity_title') or job.get('title')).get('recommended')
        if not chosen:
            raise RuntimeError(tr('Mise à jour appliquée, mais son programme de lancement est introuvable ; voir le journal', 'Update applied, but its launch program cannot be found; see the log'))
        launcher = Path(chosen['path'])
    job = pipe._patch(jid, prefix=game.get('prefix'), install_work_root='', install_stage='scan', install_progress=100,
                      install_progress_indeterminate=False, install_message=tr('Mise à jour appliquée · enregistrement', 'Update applied · saving'))
    result = pipe._register(job, launcher, game.get('runner') or temp['runner'], target, game.get('compat_tool') or temp.get('compat_tool') or '')
    if result.get('ok') and not pipe._keep_payload(job):
        cleanup_after_commit(pipe, job)
    return result
