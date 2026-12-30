"""Keep a fully extracted LinuxRuleZ staging tree when its placement fails.

A 100+ GB YAD Simple Installer payload takes about an hour to extract on a the console. When
the placement step failed (existing folder refused, volume offline, ...) the extracted
tree was deleted and every retry extracted it again. A marker written after a verified
extraction lets the next attempt of the same job reuse the tree while the installer file
is unchanged. The marker is removed before the first file leaves the staging tree, so a
partially placed tree is never reused; cancelling the job still deletes the staging.
"""
import json
import os
from pathlib import Path

MARKER = '.gd-ysi-extracted.json'


def _fingerprint(selected, info):
    st = os.stat(selected)
    info = info or {}
    return {'installer': str(Path(selected)), 'size': st.st_size, 'mtime_ns': st.st_mtime_ns,
            'name': str(info.get('name') or ''), 'archive_size': int(info.get('archive_size') or 0)}


def mark_extracted(work_base, selected, info, expected):
    """Durably record that ``expected`` is the complete payload extracted from ``selected``."""
    path = Path(work_base) / MARKER
    tmp = path.with_name(MARKER + '.tmp')
    data = dict(_fingerprint(selected, info), dir=Path(expected).name)
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as fh:
        json.dump(data, fh)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def resumable_extraction(work_base, selected, info):
    """Extracted payload directory reusable for this installer, else None."""
    base = Path(work_base)
    try:
        fd = os.open(base / MARKER, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, encoding='utf-8') as fh:
            data = json.load(fh)
        want = _fingerprint(selected, info)
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or any(data.get(k) != v for k, v in want.items()):
        return None
    name = str(data.get('dir') or '')
    if not name or Path(name).name != name or name in {'.', '..'}:
        return None
    out = base / name
    return out if out.is_dir() and not out.is_symlink() else None


def drop_marker(work_base):
    for name in (MARKER, MARKER + '.tmp'):
        try:
            (Path(work_base) / name).unlink()
        except OSError:
            pass


__all__ = ['MARKER', 'drop_marker', 'mark_extracted', 'resumable_extraction']
