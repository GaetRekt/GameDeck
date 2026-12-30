"""Background acquisition of a standalone client into its private space: readable progress, cancellation.

The space is `tools/community-standalone/<pair>/`, with a `receipt.json` of kind `gamedeck-standalone-workspace`.
The file is downloaded into a temporary folder, checked against the pinned size and SHA-256, and only then placed: a
wrong file leaves nothing behind. The network stays outside the commit lock. A recipe may pin several files (OldUnreal:
image, patch…); each one already here whole is kept, a stopped one starts again from its beginning (no partial file).
"""
import hashlib
import json
import os
import shutil
import stat
import threading
import uuid
from pathlib import Path

from .managed_runtime_tree import ensure_dir, tool_lease
from .managed_runtime_workspace import Workspace, directory_fd
from .user_io import safe_read_bytes
from .i18n import tr

ROOT, KIND = 'community-standalone', 'gamedeck-standalone-workspace'
_JOBS, _LOCK = {}, threading.Lock()


class Cancelled(Exception): pass


def space_of(tools, pid):
    return Path(tools) / ROOT / pid


def receipt(space):
    try:
        data = json.loads(safe_read_bytes(Path(space) / 'receipt.json', max_bytes=4096))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def _place(fd, name, source, user, mode):
    """Copy `source` into the held folder as `name` (owned by the user, `mode`), through a temporary name."""
    temp = '.' + name + '.' + uuid.uuid4().hex + '.tmp'
    out = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=fd)
    try:
        with os.fdopen(out, 'wb') as target, open(source, 'rb') as stream:
            shutil.copyfileobj(stream, target, 1024 * 1024)
            target.flush(); os.fsync(target.fileno())
            if user and user.privileged:
                os.fchown(target.fileno(), user.uid, user.gid)
            os.fchmod(target.fileno(), mode)
        os.replace(temp, name, src_dir_fd=fd, dst_dir_fd=fd)
    finally:
        with __import__('contextlib').suppress(FileNotFoundError):
            os.unlink(temp, dir_fd=fd)


def present(space, recipe):
    """The client is in the space: the pinned file at its size, or — for an installer removed once it ran (CnCNet) —
    the program it installed (`marker`)."""
    marker = recipe.get('marker')
    try:
        entry = os.lstat(Path(space) / (marker or recipe['file']))
    except OSError:
        return False
    return stat.S_ISREG(entry.st_mode) and (bool(marker) or entry.st_size == recipe['size']) and receipt(space).get('content') == recipe['key']


def acquire(manager, recipe, pid, progress=None):
    space = space_of(manager.tools, pid)
    with tool_lease(manager, 'standalone-' + pid):
        ensure_dir(manager, space.parent); ensure_dir(manager, space)
        with directory_fd(space, manager.user) as fd:
            held = Path('/proc/self/fd') / str(fd)
            owned = receipt(held)
            if (held / 'receipt.json').exists() and (owned.get('kind') != KIND or owned.get('pair_id') != pid):
                raise RuntimeError(tr('Dossier du client non géré par le Catalogue : préservé', 'Client folder not managed by the Catalog: preserved'))
            files = [(recipe['file'], recipe['url'], recipe['size'], recipe['sha256']), *recipe.get('extras', ())]
            whole = lambda name, url, size, sha: (held / name).is_file() and not (held / name).is_symlink() and (held / name).stat().st_size == size and _digest(held / name) == sha
            # installed already (marker), or files already here from a preparation that failed: used again
            wanted = [] if present(held, recipe) and recipe.get('marker') else [item for item in files if not whole(*item)]
            if not wanted:
                return {'ok': True, 'already': True, 'space': str(space)}
            if shutil.disk_usage(manager.tools).free < recipe['peak']:
                need = -(-recipe['peak'] // (1024 ** 2))
                raise RuntimeError(tr(f'Place insuffisante : il faut environ {need} Mo libres', f'Not enough room: about {need} MB free needed'))
            base = sum(item[2] for item in files) - sum(item[2] for item in wanted)
            for name, url, size, sha in wanted:   # several files (OldUnreal: image, patch…), one progress; GameDeck's own name (Python's is refused by OldUnreal's mirrors)
                with Workspace(manager.tools, '.community-standalone-') as work:
                    temp = work.path / 'download'
                    manager._download_https(url, temp, headers={'User-Agent': 'GameDeck/2.2'}, timeout=7200, max_bytes=size, progress=progress and (lambda done, total, b=base: progress(b + int(done or 0), total)))
                    if temp.stat().st_size != size or _digest(temp) != sha:
                        raise RuntimeError(tr('Source modifiée : taille ou empreinte du client inattendue, rien n’a été posé', 'Source changed: unexpected client size or fingerprint, nothing was placed'))
                    work.verify()
                    with manager._commit_lock:
                        manager._check_running()
                        current, now = space.lstat(), os.fstat(fd)
                        if not stat.S_ISDIR(current.st_mode) or (current.st_dev, current.st_ino) != (now.st_dev, now.st_ino):
                            raise RuntimeError(tr('Dossier du client déplacé', 'Client folder moved'))
                        _place(fd, name, temp, manager.user, 0o755)
                        record = work.path / 'receipt.json'
                        record.write_text(json.dumps({'kind': KIND, 'pair_id': pid, 'content': recipe['key'], 'version': recipe['version']}, sort_keys=True))
                        _place(fd, 'receipt.json', record, manager.user, 0o644)
                base += size
    return {'ok': True, 'already': False, 'space': str(space)}


def shown(job):
    return {k: job.get(k) for k in ('state', 'stage', 'done', 'total', 'error', 'content')} if job else {'state': 'idle'}


def state(pid):
    with _LOCK:
        return shown(_JOBS.get(pid))


def cancel(pid):
    with _LOCK:
        job = _JOBS.get(pid)
        if not job or job['state'] != 'running':
            return {'ok': True, 'cancelled': False}
        job['cancel'] = True
    return {'ok': True, 'cancelled': True}


def start(manager, recipe, pid, finish, thread=threading.Thread):
    """Start (or report) the acquisition of `recipe` for `pid`; `finish(space)` records the association once placed."""
    with _LOCK:
        job = _JOBS.get(pid)
        if job and job['state'] == 'running':
            return shown(job)
        job = _JOBS[pid] = {'state': 'running', 'stage': 'download', 'done': 0, 'total': recipe['size'] + sum(e[2] for e in recipe.get('extras', ())), 'error': '',
                            'content': recipe['key'], 'cancel': False}

    def progress(done, total):
        if job['cancel']:
            raise Cancelled()
        job['done'] = int(done or 0)

    def run():
        try:
            placed = acquire(manager, recipe, pid, progress)
            if job['cancel']:
                raise Cancelled()
            job.update(stage='prepare', done=job['total']); finish(placed['space'])
            job.update(state='done', stage='done')
        except BaseException as exc:   # a cancellation can surface as the transport's own stop
            from .redaction import redact_text
            job.update(state='cancelled' if job['cancel'] else 'failed',
                       error='' if job['cancel'] else redact_text(exc) or tr('Installation du client impossible', 'Client install impossible'))
    thread(target=run, daemon=True, name='gamedeck-standalone').start()
    return shown(job)
