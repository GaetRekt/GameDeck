"""Identify HTTP children from their pointer or exact owned staging namespace."""
from pathlib import PurePosixPath


def _absolute(value):
    if not isinstance(value, (str, PurePosixPath)):
        return None
    text = str(value)
    if not text or len(text) > 4096 or '\\' in text or any(ord(c) < 32 for c in text):
        return None
    path = PurePosixPath(text)
    return path if path.is_absolute() and '..' not in path.parts else None


def managed_download_ids(jobs, downloads, root=None):
    parents = [row for row in jobs if row.get('type') == 'direct']
    managed = {str(row['current_download_id']) for row in parents if row.get('current_download_id')}
    staging = _absolute(root)
    if staging is None:
        return managed
    # Error/cancel may have cleared current_download_id. Target ownership survives
    # even after cleanup; compare lexical paths, without stat/resolve or title guesses.
    children = {}
    for row in downloads:
        target = _absolute(row.get('target'))
        if target is not None and row.get('id'):
            children.setdefault(target.parent, set()).add(str(row['id']))
    for row in parents:
        directory = _absolute(row.get('save_path'))
        if directory is not None and directory.parent == staging and directory.name == str(row.get('id') or ''):
            managed.update(children.get(directory, ()))
    return managed
