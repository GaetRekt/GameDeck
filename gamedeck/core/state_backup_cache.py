"""Narrow exclusions for reproducible state, never a cleanup of live files."""
import os
import re
import stat
from pathlib import Path

from .atomic_io import atomic_open_read
from .json_stream import DROP, load_json_stream

# ArtworkManager.fetch names its HTTPS cache this way. Selections and URLs,
# including artwork_manual, remain in catalog.json/library.json. Arbitrary
# artwork files and nested personal directories are kept in the backup.
_ART = re.compile(r'[A-Za-z0-9._-]+-(?:cover|hero|logo|header|icon)-[0-9a-f]{10}\.(?:png|jpg|jpeg|webp|img)(?:\.part)?$')
_TEMP = re.compile(r'\.(catalog\.json|steam-search-cache\.json)\.(?:[0-9a-f]{24}|[a-z0-9_]{8})\.tmp$')
_INDEX = re.compile(r'catalog\.json\.(?:index|browse)\.sqlite(?:-wal|-shm|-journal)?$')
CACHE_POLICY = 'Generated HTTPS artwork cache, catalogue SQLite indexes and committed catalogue temporary files excluded; custom files and artwork selections retained.'


def _identity(st):
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def _valid_committed(path, validated):
    """Keep recovery files on uncertainty; never repair/quarantine the live file.

    Validation is shared only within this inventory and this exact file identity.
    Drop decoded array rows immediately instead of retaining a rich catalogue.
    """
    identity = None
    try:
        before = path.lstat()
        if not stat.S_ISREG(before.st_mode):
            return False
        identity = _identity(before)
        previous = validated.get(path)
        if previous and previous[0] == identity:
            return previous[1]
        with atomic_open_read(path, max_bytes=512 * 1024 * 1024) as stream:
            if _identity(os.fstat(stream.fileno())) != identity:
                return False
            doc = load_json_stream(stream, element_hook=lambda *_: DROP)
            valid = isinstance(doc, dict) and (
                path.name != 'catalog.json' or isinstance(doc.get('games'), list))
            if _identity(os.fstat(stream.fileno())) != identity:
                return False
        if _identity(path.lstat()) != identity:
            return False
        validated[path] = (identity, valid)
        return valid
    except (OSError, ValueError, RecursionError):
        # A corrupt large catalogue must not be parsed again for every orphan.
        try:
            if identity is not None and _identity(path.lstat()) == identity:
                validated[path] = (identity, False)
        except OSError:
            pass
        return False


def reproducible_cache(root, relative, validated=None):
    rel = Path(relative)
    if len(rel.parts) == 2 and rel.parts[0] == 'artwork':
        return bool(_ART.fullmatch(rel.name))
    if len(rel.parts) != 1:
        return False
    if _INDEX.fullmatch(rel.name):
        return True
    match = _TEMP.fullmatch(rel.name)
    if match:
        committed = Path(root) / match.group(1)
        return _valid_committed(committed, validated if validated is not None else {})
    return False
