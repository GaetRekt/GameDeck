"""Resume only an owned, successful tracked Inno install; never rescan prerequisites."""
import json
import os
import stat
from pathlib import Path

from .torrent_inno_paths import MARKER, installed_candidates
from .torrent_qbit_cleanup import cleanup_after_commit
from .torrent_shared import _slim
from .i18n import tr


def completed_inno(job):
    # An update installs aside and is applied in one go: one that stopped before that starts again from its setup.
    return not job.get('update_mode') and job.get('install_kind') == 'inno' and type(job.get('installer_exit_code')) is int and job['installer_exit_code'] == 0


def completed_analysis(pipe, job):
    if not completed_inno(job):
        return None
    if job.get('id') in getattr(pipe, '_inno_runs', {}):
        raise RuntimeError(tr('Installation Inno encore en cours ; fichiers conservés', 'Inno installation still under way; files kept'))
    root = Path(str(job.get('extracted_root') or ''))
    expected = Path(pipe._final_dir(job))
    if (job.get('update_mode') or not root.is_absolute() or root.is_symlink() or not root.is_dir()
            or not pipe.installer._managed(root) or root != expected
            or any(str(root) != job.get(key) for key in ('install_destination', 'install_work_root'))):
        raise RuntimeError(tr('Destination Inno terminée non vérifiée ; fichiers conservés', 'Finished Inno destination not verified; files kept'))
    try:
        fd = os.open(root / MARKER, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0))
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > 4096:
                raise ValueError('marker')
            record = json.loads(stream.read(4097))
        if record != {'schema': 1, 'job_id': job['id']}:
            raise ValueError('owner')
    except (OSError, ValueError, TypeError) as exc:
        raise RuntimeError(tr('Propriété du dossier Inno non vérifiée ; fichiers conservés', 'Ownership of the Inno folder not verified; files kept')) from exc
    return installed_candidates(pipe, root, job.get('recipe') or {}, title=job.get('identity_title') or job.get('title'))


def finalize_completed(pipe, job, candidate, runner):
    analysis = completed_analysis(pipe, job)
    rows = analysis['candidates']
    chosen = next((row for row in rows if candidate in (row['path'], row['relative'])), None) if candidate else (rows[0] if len(rows) == 1 else None)
    if not chosen:
        patched = pipe._patch(job['id'], status='needs-selection', analysis=_slim(analysis))
        return {'ok': True, 'needs_selection': True, 'analysis': analysis, 'job': patched}
    pipe._validate_update_identity(job, chosen)
    selected_runner = runner if runner in {'wine', 'proton', 'umu'} else job.get('installer_runner') or 'proton'
    result = pipe._register(job, Path(chosen['path']), selected_runner, Path(analysis['root']), job.get('compat_tool') or '')
    if result.get('ok') and not pipe._keep_payload(job):
        cleanup_after_commit(pipe, job)
    return result


def analyze_ready(pipe, job):
    root = pipe._payload_root(job)
    if not str(job.get('save_path') or '') or not root.exists():
        return {'ok': False, 'error': tr('Fichiers téléchargés introuvables (le téléchargeur tourne-t-il sur la console, avec accès au dossier ?)', 'Downloaded files not found (does the downloader run on the console, with access to the folder?)')}
    analysis = completed_analysis(pipe, job)
    if analysis is None:
        from .inno_interrupted import interrupted_inno;analysis = interrupted_inno(pipe, job)   # A setup that finished during a restart
    if analysis is None:
        analysis = pipe.analyzer.analyze(root, job.get('recipe'), title=job.get('identity_title') or job.get('title'))
    from .payload_unrecognised import with_reason
    analysis = with_reason(analysis, root)   # An analysis with no candidate says what the payload holds
    return {'ok': True, 'analysis': analysis, 'job': pipe._patch(job['id'], analysis=_slim(analysis))}
