"""A tracked Inno setup that finished while GameDeck restarted.

The installer's exit was never recorded, so the job came back « ready » and finalizing searched the Wine prefix — where
Proton's own `steam.exe` was registered as the game. When the job's own destination (managed, expected, marked as this
job's) holds Inno's uninstaller, the game is registered from there; « Continuer l’installation » no longer runs the setup
again, and the job stays « ready » (the queue of automatic installs is never held)."""
import json
import os
import re
import stat
from pathlib import Path

from .torrent_inno_paths import MARKER, installed_candidates
from .torrent_inno_resume import completed_inno, finalize_completed
from .torrent_qbit_cleanup import cleanup_after_commit
from .torrent_shared import _slim
from .i18n import tr

_UNINSTALLER = re.compile(r'unins\d{3}\.(?:dat|exe)', re.I)


def uninstaller_written(root):
    """Inno writes its uninstaller (unins000.dat / .exe) into the game's folder once the files are in place."""
    try:
        return any(_UNINSTALLER.fullmatch(p.name) and p.is_file() and not p.is_symlink() for p in Path(str(root)).iterdir())
    except OSError:
        return False

_REDIST = {'_redist', 'redist', '_commonredist', 'commonredist', 'directx', 'vcredist', 'dotnet'}


def setup_finished(root, job=None, limit=200000):
    """Inno writes ``unins000`` when it *starts*, before the files — 2.1 MB of folders
    and the uninstaller were taken for a finished setup. Finished means also: a program of the game (an ``.exe`` of at
    least 512 KB, not the uninstaller, outside the redistributables) and, when the download's size is known, at least half
    of it installed. Read only, bounded, symbolic links never followed."""
    if not uninstaller_written(root):
        return False
    program, total, seen = False, 0, 0
    for path, dirs, files in os.walk(str(root), followlinks=False):
        dirs[:] = [d for d in dirs if d.casefold() not in _REDIST]
        for name in files:
            seen += 1
            if seen > limit:
                break
            try:
                info = os.lstat(os.path.join(path, name))
            except OSError:
                continue
            if stat.S_ISREG(info.st_mode):
                total += info.st_size
                program = program or (name.casefold().endswith('.exe') and not _UNINSTALLER.fullmatch(name) and info.st_size >= 512 * 1024)
    try:
        size = int((job or {}).get('size') or 0)
    except (TypeError, ValueError):
        size = 0
    return program and (size <= 0 or total * 2 >= size)


def restart_note(job):
    """At GameDeck's start, a tracked Inno setup interrupted by the restart whose uninstaller
    is already in the game's folder had finished: « Continuer l’installation » registers the game from there instead of
    running the setup again. The job stays « ready », so the queue of automatic installs is never held."""
    if (job.get('install_kind') != 'inno' or job.get('update_mode') or job.get('installer_exit_code') is not None
            or not job.get('install_destination') or not setup_finished(job['install_destination'], job)):
        return {}
    return {'error': None, 'install_message': tr('L’installeur avait terminé avant le redémarrage du Catalogue · Continuer l’installation enregistre le jeu sans le réinstaller',
                                                 'The installer had finished before the Catalog restarted · Continue the install registers the game without installing it again')}

_NOTE = ('L’installeur avait terminé avant le redémarrage de GameDeck · Continuer l’installation enregistre le jeu sans le réinstaller',
         'The installer had finished before GameDeck restarted · Continue the install registers the game without installing it again')


def stale_note(job):
    """An earlier version wrote « the installer had finished » on a job whose setup had only begun (its
    unins000 is written first). At each start, that note is checked again against `setup_finished`; when it no longer
    holds, the job says what it is: an installation interrupted by a restart, to continue."""
    if job.get('install_message') not in _NOTE or job.get('install_kind') != 'inno':
        return {}
    dest = job.get('install_destination')
    if dest and setup_finished(dest, job):
        return {}
    return {'install_message': tr('Extraction / installation interrompue', 'Extraction / installation interrupted'),
            'error': tr('Installation interrompue par redémarrage du Catalogue — relancer « Continuer l’installation ».', 'Installation interrupted by a restart of the Catalog — use Continue installation again.')}


def interrupted_inno(pipe, job):
    """GameDeck restarted during a tracked Inno install, so the
    installer's exit was never recorded — yet the setup finished (the game and its unins000 in its folder). Finalizing
    then searched the Wine prefix and registered the `steam.exe` Proton puts there. When the job's own destination (same
    checks as a completed one: managed, expected, marked as this job's) holds Inno's uninstaller, its executables are
    the candidates. None when anything does not hold: the prefix path stays as before."""
    if (job.get('update_mode') or job.get('install_kind') != 'inno' or job.get('installer_exit_code') is not None
            or job.get('id') in getattr(pipe, '_inno_runs', {})):
        return None
    root = Path(str(job.get('install_destination') or ''))
    try:
        expected = Path(pipe._final_dir(job))
    except Exception:
        return None
    if (not root.is_absolute() or root.is_symlink() or not root.is_dir() or root != expected
            or not pipe.installer._managed(root) or not setup_finished(root, job)):
        return None
    try:
        fd = os.open(root / MARKER, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0))
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > 4096:
                return None
            if json.loads(stream.read(4097)) != {'schema': 1, 'job_id': job['id']}:
                return None
    except (OSError, ValueError, TypeError):
        return None
    return installed_candidates(pipe, root, job.get('recipe') or {}, title=job.get('identity_title') or job.get('title'))

def finalize_interrupted(pipe, job, analysis, candidate, runner):
    rows = analysis['candidates']
    chosen = next((row for row in rows if candidate in (row['path'], row['relative'])), None) if candidate else (rows[0] if len(rows) == 1 else None)
    if not chosen:
        patched = pipe._patch(job['id'], status='needs-selection', analysis=_slim(analysis), extracted_root=str(analysis['root']))
        return {'ok': True, 'needs_selection': True, 'analysis': analysis, 'job': patched}
    pipe._validate_update_identity(job, chosen)
    pipe._patch(job['id'], extracted_root=str(analysis['root']), installer_exit_recovered=True)
    selected_runner = runner if runner in {'wine', 'proton', 'umu'} else job.get('installer_runner') or 'proton'
    result = pipe._register(job, Path(chosen['path']), selected_runner, Path(analysis['root']), job.get('compat_tool') or '')
    if result.get('ok') and not pipe._keep_payload(job):
        cleanup_after_commit(pipe, job)
    return result

def finish_tracked_setup(pipe, job, chosen, runner):
    """« Continuer l’installation » on a job whose tracked setup already finished — recorded, or while GameDeck
    restarted: register the game the setup installed instead of running the setup again. None when that is not the case."""
    if not chosen or str(chosen.get('kind') or '').endswith('installer'):
        return None
    if completed_inno(job):   # cleans the download, as finalize does
        return finalize_completed(pipe, job, str(chosen.get('path') or ''), runner)
    recovered = interrupted_inno(pipe, job)
    return None if recovered is None else finalize_interrupted(pipe, job, recovered, str(chosen.get('path') or ''), runner)
