"""What an installation put in a game folder, and what an update may take away.

An update lays the new version over the installed one and never deleted anything, so that
saves, mods and settings survive. A game that renames its files between two versions then
kept both: 13 GB instead of 7.5 for Hollow Knight on a console.

With the list of what GameDeck itself placed — path, size, modification time — an update
takes away exactly the files of the previous version that the new one no longer has and
that nobody touched since. A save, a mod or a changed setting is in no list, or no longer
matches its entry: it stays. A game installed before this record existed has no list:
nothing is removed from it. Only a release declared a whole game removes anything: what a
patch or a DLC pack does not carry is still needed.
"""
import gzip
import hashlib
import json
import os
import re
import stat
import time
from pathlib import Path, PurePosixPath

from .release_content import extract_content_kind

SCHEMA = 1
# Below this share of what the previous version weighed, a payload is taken for a patch.
FULL_SHARE = 0.7
_PARTIAL = re.compile(r'(?i)(?<![a-z])(update|patch|hotfix|crack\W?(?:fix|only)|fix\W?only|dlc\W?(?:pack|only|unlocker)|add\W?on|language\W?pack|soundtrack\W?only|trainer)(?![a-z])')
_NAMES = ('release_title', 'payload_title', 'display_title', 'name', 'title')


def _store(pipeline):
    return Path(pipeline.update_safety.root) / 'payloads'


def _file(store, root):
    return Path(store) / (hashlib.sha256(str(Path(root).absolute()).encode('utf-8', 'surrogatepass')).hexdigest()[:24] + '.json.gz')


def _sign(path):
    try:
        st = os.lstat(path)
    except OSError:
        return None
    return [st.st_size, st.st_mtime_ns] if stat.S_ISREG(st.st_mode) else None


def scan(root, paths=None):
    """``{relative path: [size, mtime_ns]}`` of the regular files under ``root``: all, or the listed absolute ones."""
    root, out = Path(root).absolute(), {}
    if paths is None:
        paths = (Path(folder) / name for folder, _dirs, names in os.walk(root) for name in names)
    for path in paths:
        try:
            rel = Path(path).absolute().relative_to(root).as_posix()
        except ValueError:
            continue
        sign = _sign(path)
        if sign:
            out[rel] = sign
    return out


def load(store, dst):
    """``(record, base)``: the record of ``dst`` or of a folder just above it, and where ``dst`` is inside it."""
    dst = Path(dst).absolute()
    for root in (dst, *list(dst.parents)[:2]):
        try:
            with gzip.open(_file(store, root), 'rt', encoding='utf-8') as fh:
                doc = json.load(fh)
        except (OSError, ValueError, EOFError):
            continue
        if isinstance(doc, dict) and doc.get('schema') == SCHEMA and doc.get('root') == str(root) and isinstance(doc.get('files'), dict):
            return doc, dst.relative_to(root).as_posix().strip('.')
    return None, ''


def save(store, root, files, game_id='', keep_previous=False):
    """`keep_previous`: the record being replaced is kept beside the new one, for a rollback of this update."""
    store, root = Path(store), Path(root).absolute()
    store.mkdir(parents=True, exist_ok=True)
    os.chmod(store, 0o700)
    path = _file(store, root)
    if keep_previous and path.is_file():
        os.replace(path, path.with_name(path.name + '.prev'))
    tmp = path.with_name(path.name + '.tmp')
    with gzip.open(tmp, 'wt', encoding='utf-8', compresslevel=5) as fh:
        json.dump({'schema': SCHEMA, 'root': str(root), 'game_id': str(game_id or ''), 'recorded_at': int(time.time()), 'files': files}, fh, ensure_ascii=False, separators=(',', ':'))
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def forget(safety, root):
    """An uninstalled game needs no record."""
    try:
        if safety is not None and root:
            path = _file(Path(safety.root) / 'payloads', root)
            path.unlink(missing_ok=True)
            path.with_name(path.name + '.prev').unlink(missing_ok=True)
    except OSError:
        pass


def _under(base, rel):
    return f'{base}/{rel}' if base else rel


def whole_game(job):
    """True only when the release is declared a whole game and nothing in its names says otherwise.

    What a patch, a DLC pack or a language pack does not carry is still needed: none of them may take anything away.
    A release whose source does not say what it contains takes nothing away either."""
    names = ' '.join(str(job.get(k) or '') for k in _NAMES)
    return extract_content_kind(names, job) == 'full' and not _PARTIAL.search(names)


def retirable(record, base, dst, payload, job, executable=''):
    """Paths, relative to ``dst``, of the previous version's files this payload makes obsolete.

    ``payload`` is ``{relative path: size}`` of what is about to be laid over ``dst``."""
    if not record or not payload or not whole_game(job):
        return []
    prefix = f'{base}/' if base else ''
    before = {rel[len(prefix):]: sign for rel, sign in record['files'].items() if rel.startswith(prefix)}
    weight = sum(int(sign[0]) for sign in before.values())
    if not weight or sum(payload.values()) < FULL_SHARE * weight:
        return []
    carried = {rel.casefold() for rel in payload}
    dst = Path(dst)
    gone = [rel for rel, sign in before.items() if rel.casefold() not in carried and _sign(dst / rel) == list(sign)]
    try:
        launcher = Path(executable).absolute().relative_to(dst.absolute()).as_posix() if executable else ''
    except ValueError:
        launcher = ''
    # A whole game brings the program it is started with: without one of the registered program's kind, nothing goes.
    if not launcher or not any(PurePosixPath(rel).suffix.casefold() == PurePosixPath(launcher).suffix.casefold() for rel in payload):
        return []
    return gone


class Retire:
    """One update's plan: the record found, and the files to take away."""
    def __init__(self, record=None, base='', paths=()):
        self.record, self.base, self.paths = record, base, list(paths)


def plan_retire(pipeline, job, src, dst, executable=''):
    """Before an overlay: what the previous version left that the new one no longer has."""
    try:
        record, base = load(_store(pipeline), dst)
        if not record or pipeline.settings.get().get('update_remove_old_files', True) is False:
            return Retire(record, base)
        payload = {rel: sign[0] for rel, sign in scan(src).items()}
        return Retire(record, base, retirable(record, base, dst, payload, job, executable))
    except Exception as exc:  # the record is a convenience: never the reason an update fails
        pipeline._log('warning', f'Fichiers de l’ancienne version non examinés : {type(exc).__name__}')
        return Retire()


def record_overlay(pipeline, job, dst, plan, result):
    """After an overlay: the record now describes the version just placed."""
    try:
        dst = Path(dst).absolute()
        root = Path(plan.record['root']) if plan.record else dst
        files = dict(plan.record['files']) if plan.record else {}
        retired = [rel for rel in (result.get('retired') or [])]
        freed = sum(int((files.pop(_under(plan.base, rel), None) or [0])[0]) for rel in retired)
        files.update(scan(root, result.get('touched') or ()))
        save(_store(pipeline), root, files, job.get('update_target_game_id') or job.get('source_id'), keep_previous=plan.record is not None)
        if retired:
            pipeline._patch(job['id'], update_removed_files=len(retired), update_removed_bytes=freed)
            pipeline._trace_install(job['id'], 'old-files', f'{len(retired)} fichier(s) de l’ancienne version retiré(s) : la nouvelle ne les a plus', files=len(retired), bytes=freed)
    except Exception as exc:
        pipeline._log('warning', f'Liste des fichiers installés non enregistrée : {type(exc).__name__}')


def record_fresh(pipeline, job, final):
    """After a first placement: everything in the folder came from the installation."""
    try:
        save(_store(pipeline), final, scan(final), job.get('source_id'))
    except Exception as exc:
        pipeline._log('warning', f'Liste des fichiers installés non enregistrée : {type(exc).__name__}')



def after_rollback(pipeline, target):
    """An update was rolled back: the record describes the previous version again.

    Measured on a console: after a rollback the record still listed the files of the version just
    removed, so the next update would have left the old version's files behind once more."""
    try:
        target = Path(target).absolute()
        for root in (target, *list(target.parents)[:2]):
            path = _file(_store(pipeline), root)
            previous = path.with_name(path.name + '.prev')
            if previous.is_file():
                os.replace(previous, path)
                return True
            if path.is_file():
                path.unlink()  # It describes files that are gone: better none than a wrong one.
                return False
    except OSError:
        pass
    return False
