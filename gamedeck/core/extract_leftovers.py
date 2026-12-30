"""The hidden folders a job unpacks into, beside the game's final folder (``.gd-extract-<job>-<depth>``, ``.gd-gog-<job>``).

They used to go only when the same line ran again. An unpacking cut hard (power, a reload of GameDeck) and then cancelled
left tens of gigabytes hidden in the games' folder for good. The line now names the folder they are in, and its cancel
removes them, each one only if a job may remove it (install_cancel.disposable). A line cut and then gone from the list
(cleared, installed by another way) is found at the next start: its folders are removed then."""
import re
import shutil
import threading
from pathlib import Path


def noted(pipeline, job, parent):
    """Written on the line before the first byte is unpacked, so a cancel after a restart still finds them."""
    if str(job.get('extract_parent') or '') != str(parent):
        pipeline._patch(job['id'], extract_parent=str(parent))
        job['extract_parent'] = str(parent)


def dropped(pipeline, job):
    """Removes this job's unpacking folders; returns how many were removed."""
    from .install_cancel import disposable
    jid, parent = str(job.get('id') or ''), Path(str(job.get('extract_parent') or ''))
    if not jid or not parent.is_absolute():
        return 0
    mine = re.compile(r'\.gd-(?:extract-' + re.escape(jid) + r'-\d+|gog-' + re.escape(jid) + r')')
    removed = 0
    try:
        found = [p for p in parent.iterdir() if mine.fullmatch(p.name) and p.is_dir() and not p.is_symlink()]
    except OSError:
        return 0
    for path in found:
        if disposable(pipeline, job, path):
            shutil.rmtree(path, ignore_errors=True)
            removed += not path.exists()
    return removed


_ANY = re.compile(r'\.gd-(?:extract-.+-\d+|gog-.+)')


def _mine(jid):
    return re.compile(r'\.gd-(?:extract-' + re.escape(jid) + r'-\d+|gog-' + re.escape(jid) + r')')


def _held(pipeline, name):
    """Whether a line still going (any status but installed or cancelled) owns this folder name, read from the store now."""
    from .torrent_shared import TERMINAL_STATES
    rows = [row for row in pipeline.store.load() if isinstance(row, dict)]
    return any(_mine(str(row.get('id'))).fullmatch(name) for row in rows if row.get('id') and row.get('status') not in TERMINAL_STATES)


def orphans(pipeline):
    """The unpacking folders no line still going holds: in the folders games are installed into and in those the lines named.

    A line that is cancelled, installed or gone from the list never comes back to its folder; a line still going (« ready »
    after a cut, « error », « needs-selection »…) keeps its folder, which its next run or its cancel removes."""
    parents = []
    try:
        parents += [Path(root) for root in pipeline.installer._allowed_roots()]
    except Exception:
        pass
    parents += [Path(str(row.get('extract_parent'))) for row in pipeline.store.load()
                if isinstance(row, dict) and Path(str(row.get('extract_parent') or '')).is_absolute()]
    found, seen = [], set()
    for parent in parents:
        try:
            entries = list(parent.iterdir())
        except OSError:
            continue
        for path in entries:
            if path in seen or not _ANY.fullmatch(path.name) or path.is_symlink() or not path.is_dir():
                continue
            seen.add(path)
            if not _held(pipeline, path.name):
                found.append(path)
    return found


def sweep_at_start(pipeline):
    """At GameDeck's start (no unpacking of this run has begun): the folders found are removed in the background, each one
    checked again just before, so a line started meanwhile keeps its own. Returns the thread, or None when nothing is left."""
    from .install_cancel import disposable
    try:
        found = orphans(pipeline)
    except Exception as exc:
        pipeline._log('warning', f'dossiers de décompression laissés : {exc}')
        return None
    if not found:
        return None

    def run():
        removed = 0
        for path in found:
            try:
                if _held(pipeline, path.name) or path.is_symlink() or not disposable(pipeline, {}, path):
                    continue
                shutil.rmtree(path, ignore_errors=True)
                removed += not path.exists()
            except Exception as exc:
                pipeline._log('warning', f'dossier de décompression laissé : {exc}')
        if removed:
            pipeline._log('info', f'dossiers de décompression laissés par une installation coupée retirés : {removed}')
    thread = threading.Thread(target=run, name='gamedeck-unpack-leftovers', daemon=True)
    thread.start()
    return thread


__all__ = ['dropped', 'noted', 'orphans', 'sweep_at_start']
