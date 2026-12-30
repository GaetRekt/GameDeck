"""A game installed from a file the user already has: a USB stick, a drive, the home folder.

The file is read where it lies, never moved, renamed or deleted. The job it makes is an ordinary transfer, already
« prêt » (type ``local``): the same analysis, extraction, Inno setup, registration and Steam shortcut as a download
whose bytes are complete. ``content_path`` names the file itself; ``save_path`` is the job's own staging folder,
empty unless a repack's setup is unpacked there — every cleanup of the pipeline only ever removes that folder
(``torrent_qbit_cleanup._safe_staging``). The one step that moved a payload, placing a lone program in its game folder,
copies a local source instead (``owned_payload``).

What is accepted: a regular file (never a symbolic link, nor a path that goes through one) below a removable-media
folder (/run/media, /media, /mnt) or the user's home, outside GameDeck's own data, ending in .zip, .7z, .rar, .exe or
.001. The volumes beside it (``.part1.rar``…, ``.rar`` + ``.r00``…, ``.001``…) are found, must all be there, and the
first one is the file that is opened: 7-Zip reads the others from the same folder.
"""
from __future__ import annotations

import os
import re
import stat
import threading
import time
import uuid
from pathlib import Path

from .i18n import tr
from .path_policy import _canonical
from .safety import gamedeck_data_root, is_within, safe_id, validate_install_root

MEDIA_ROOTS = ('/run/media', '/media', '/mnt')
EXTENSIONS = ('.zip', '.7z', '.rar', '.exe', '.001')
MAX_BYTES = 512 * 1024 ** 3      # every volume together
MAX_VOLUMES = 999
MAX_LISTED = 20000               # names read in the file's folder to find its volumes
RUNNERS = {'auto', 'native', 'wine', 'proton', 'umu'}
_PART = re.compile(r'(?i)(.+)\.part(\d{1,4})\.rar')
_SPLIT = re.compile(r'(.+)\.(\d{3})')
_OLD_RAR = re.compile(r'(?i)(.+)\.r(\d{2,3})')
_TAGS = re.compile(r'(?i)^(?:setup|install(?:er)?)(?:[ _-]+|$)')


def _refuse(fr, en):
    return None, tr(fr, en)


def roots(home):
    """The folders a local file may come from: the mounted media folders, then the home folder."""
    return [*MEDIA_ROOTS, str(_canonical(Path(os.path.abspath(str(home)))))]


def start_folder(home):
    """Where the picker opens: the first media folder that holds something, else the home folder."""
    for raw in MEDIA_ROOTS:
        try:
            with os.scandir(raw) as entries:
                if any(not entry.name.startswith('.') for entry in entries):
                    return raw
        except OSError:
            continue
    return str(home)


def _regular(path):
    try:
        info = os.lstat(path)
    except OSError:
        return None
    return info if stat.S_ISREG(info.st_mode) else None


def _siblings(folder, pattern, stem):
    """{number: path} of the files of ``folder`` named like ``pattern`` with this stem (bounded listing)."""
    found = {}
    try:
        with os.scandir(folder) as entries:
            for index, entry in enumerate(entries):
                if index >= MAX_LISTED:
                    break
                match = pattern.fullmatch(entry.name)
                if match and match.group(1) == stem:
                    found[int(match.group(2))] = Path(folder) / entry.name
    except OSError:
        return {}
    return found


def volumes(path):
    """The ordered volumes of the archive ``path`` belongs to (the first one first), or [] when one is missing."""
    path = Path(path)
    for pattern, first in ((_PART, 1), (_SPLIT, 1)):
        match = pattern.fullmatch(path.name)
        if match:
            found = _siblings(path.parent, pattern, match.group(1))
            numbers = sorted(found)
            if not numbers or numbers[0] != first or numbers != list(range(first, first + len(numbers))):
                return []
            return [found[n] for n in numbers]
    if path.suffix.lower() == '.rar':
        found = _siblings(path.parent, _OLD_RAR, path.stem)
        numbers = sorted(found)   # « game.rar », then « game.r00 », « game.r01 »…
        if numbers and numbers != list(range(numbers[0], numbers[0] + len(numbers))):
            return []
        return [path, *(found[n] for n in numbers)]
    return [path]


def check_source(raw, home):
    """(the first volume, [every volume], their size) or (None, reason) for a file proposed by the user."""
    text = str(raw or '').strip() if isinstance(raw, str) else ''
    if not text or len(text) > 4096 or '\x00' in text or not text.startswith('/'):
        return _refuse('Chemin de fichier invalide', 'Invalid file path')
    path = Path(os.path.abspath(text))
    if _canonical(Path(os.path.realpath(path))) != _canonical(path):
        return _refuse('Lien symbolique refusé : choisir le fichier lui-même', 'Symbolic link refused: choose the file itself')
    canonical = _canonical(path)
    if not any(is_within(canonical, root) for root in roots(home)):
        return _refuse('Fichier refusé : il doit se trouver sur une clé USB, un disque monté ou dans le dossier personnel',
                       'File refused: it must be on a USB stick, a mounted drive or in your home folder')
    if is_within(canonical, gamedeck_data_root(home), allow_equal=True):
        return _refuse('Fichier refusé : il appartient aux dossiers de GameDeck', 'File refused: it belongs to GameDeck’s own folders')
    low = path.name.lower()
    if not (low.endswith(EXTENSIONS) or _PART.fullmatch(path.name) or _SPLIT.fullmatch(path.name)):
        return _refuse('Format non pris en charge : .zip, .7z, .rar, .exe ou .001', 'Unsupported format: .zip, .7z, .rar, .exe or .001')
    if _regular(path) is None:
        return _refuse('Fichier introuvable ou qui n’est pas un fichier ordinaire', 'File not found, or not a regular file')
    parts = volumes(path)
    if not parts:
        return _refuse('Volumes incomplets : il manque une partie de l’archive à côté de ce fichier', 'Incomplete volumes: a part of the archive is missing beside this file')
    if len(parts) > MAX_VOLUMES:
        return _refuse('Trop de volumes pour une archive', 'Too many volumes for one archive')
    size = 0
    for part in parts:
        info = _regular(part)
        if info is None:
            return _refuse(f'Volume illisible ou lien symbolique : {part.name}', f'Unreadable volume or symbolic link: {part.name}')
        size += info.st_size
    if size <= 0:
        return _refuse('Fichier vide', 'Empty file')
    if size > MAX_BYTES:
        return _refuse('Fichier trop volumineux (plus de 512 Gio)', 'File too large (more than 512 GiB)')
    return (parts[0], parts, size), ''


def title_guess(path):
    """A title to confirm, from the file's name (its folder's for a bare « setup.exe »)."""
    path = Path(path)
    name = path.name
    for pattern in (_PART, _SPLIT, _OLD_RAR):
        match = pattern.fullmatch(name)
        if match:
            name = match.group(1)
            break
    stem = re.sub(r'(?i)\.(zip|7z|rar|exe|tar)$', '', name)
    stem = _TAGS.sub('', stem) or path.parent.name
    words = re.sub(r'_+|(?<!\d)\.|\.(?!\d)', ' ', stem)   # « v1.2 » keeps its dot
    words = re.sub(r'\s+', ' ', words).strip(' -')
    return words[:120] or path.parent.name[:120]


def owned_payload(pipe, job, path):
    """Whether the pipeline may move ``path`` away: always for a download; for a local job, only what lies in its staging."""
    return (job or {}).get('type') != 'local' or is_within(path, pipe.root)


def inspect(home, path):
    """What the confirmation screen shows before anything is written."""
    checked, error = check_source(path, home)
    if not checked:
        return {'ok': False, 'error': error}
    first, parts, size = checked
    return {'ok': True, 'path': str(first), 'name': first.name, 'title': title_guess(first), 'size': size, 'volumes': len(parts),
            'start': start_folder(home)}


def _same_source_running(pipe, source):
    live = {'ready', 'installing', 'needs-selection', 'awaiting-finalize', 'installer-launched'}
    return next((job for job in pipe.store.load() if job.get('type') == 'local' and job.get('local_source') == source
                 and job.get('status') in live), None)


def create_job(pipe, home, path, title, options=None):
    """(job, '', made now) or (None, reason, False). A second press on the same file gives back the job already made."""
    checked, error = check_source(path, home)
    if not checked:
        return None, error, False
    first, parts, size = checked
    options = options if isinstance(options, dict) else {}
    root = str(options.get('install_root') or '').strip()
    if root and (error := validate_install_root(root, home)):
        return None, error, False
    title = re.sub(r'[\x00-\x1f\x7f]+', ' ', str(title or '')).strip()[:200] or title_guess(first)
    running = _same_source_running(pipe, str(first))
    if running:
        return running, '', False
    jid = str(uuid.uuid4())
    save = pipe.root / jid
    pipe._ensure_dir(save)
    now = int(time.time())
    job = {'id': jid, 'title': title, 'install_title': title, 'provider': 'manual', 'source_id': 'local-' + safe_id(title, 40) + '-' + jid[:8],
           'origin_source': tr('Fichier local', 'Local file'), 'type': 'local', 'transport': 'local-file', 'uri': 'local:' + jid,
           'tag': '', 'hash': '', 'status': 'ready', 'state': 'ready', 'progress': 100, 'size': size, 'total_size': size,
           'downloaded': size, 'amount_left': 0, 'dlspeed': 0, 'eta': 0, 'save_path': str(save), 'content_path': str(first),
           'name': '', 'part_files': [], 'local_source': str(first), 'local_volumes': [str(p) for p in parts], 'recipe': {},
           'install_root': root, 'operation': 'install', 'update_mode': False, 'created_at': now, 'last_progress_at': now,
           'last_seen_at': now, 'install_message': tr('Fichier local · lu sur place, jamais supprimé', 'Local file · read where it lies, never deleted')}
    from .trial_run import mark_trial; mark_trial(job, options)   # A trial run says so
    pipe.store.mutate(lambda rows: rows.append(job))
    return job, '', True


def run_install(app, jid, runner='auto'):
    """The installation of a local job, as « Continuer l’installation » runs it; what it refuses is written on the line."""
    pipeline = app.torrent_pipeline
    try:
        result = app._torrent_result(jid, pipeline.install(jid, '', runner if runner in RUNNERS else 'auto'))
    except Exception as exc:  # install() reports its own failures; anything else must not leave a silent « prêt »
        from .redaction import redact_text
        result = {'ok': False, 'error': redact_text(exc)}
    error = str(result.get('error') or '').strip()
    job = pipeline.get(jid, False) or {}
    if error and not result.get('needs_selection') and job.get('status') == 'ready' and not job.get('error'):
        pipeline._patch(jid, error=error, install_message=tr('Installation impossible', 'Installation failed'))
    return result


def start(app, path, title='', options=None):
    """Makes the job and starts its installation in the background; the screen follows the job like any transfer."""
    if app is None:
        return {'ok': False, 'error': tr('Le Catalogue ne répond pas encore', 'The Catalog is not answering yet')}
    job, error, made = create_job(app.torrent_pipeline, app.home, path, title, options)
    if not job:
        return {'ok': False, 'error': error}
    if made:
        runner = str((options or {}).get('runner') or 'auto') if isinstance(options, dict) else 'auto'
        threading.Thread(target=run_install, args=(app, job['id'], runner), daemon=True, name='gamedeck-local-' + job['id'][:8]).start()
    return {'ok': True, 'job_id': job['id'], 'torrent_job': job}
