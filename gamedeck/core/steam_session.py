"""Identify the current desktop Steam process without reading arguments or tokens."""
import hashlib
import os
import threading
import time
from pathlib import Path

_LOCK = threading.Lock()
_CACHE = {}


def _process(root, pid, uid):
    try:
        path = root / str(pid)
        if path.stat().st_uid != uid or path.joinpath('comm').read_text().strip() != 'steam':
            return None
        with path.joinpath('stat').open() as handle:
            fields = handle.read(4096).rpartition(')')[2].split()
        return (int(pid), int(fields[19]))
    except (OSError, ValueError, IndexError):
        return None


def steam_session(home, proc_root=Path('/proc'), clock=time.monotonic):
    """Stable over a Decky reload, different after Steam restart, boot or user change.
    Missing Steam never falls back to an old session. Empty scans are throttled.
    """
    root = Path(proc_root)
    try:
        uid = Path(home).stat().st_uid
        boot = root.joinpath('sys/kernel/random/boot_id').read_text().strip()[:80]
        if not boot:
            return ''
    except OSError:
        return ''
    key = (str(root), uid, boot)
    with _LOCK:
        cached = _CACHE.get(key)
        now = clock()
        process = _process(root, cached['process'][0], uid) if cached and cached['process'] else None
        if cached and process == cached['process'] and process is not None:
            return cached['id']
        if cached and cached['process'] is None and 0 <= now - cached['at'] < 5:
            return ''
        matches = []
        try:
            with os.scandir(root) as entries:
                for index, entry in enumerate(entries):
                    if index >= 16384:
                        break
                    if entry.name.isdigit():
                        found = _process(root, entry.name, uid)
                        if found:
                            matches.append(found)
        except OSError:
            return ''
        process = min(matches, key=lambda p: (p[1], p[0])) if matches else None
        identity = hashlib.sha256(f'{uid}:{boot}:{process}'.encode()).hexdigest() if process else ''
        # One current user/root normally; no unbounded per-session registry.
        _CACHE.clear()
        _CACHE[key] = {'process': process, 'id': identity, 'at': now}
        return identity


def completion_fields(home):
    session = steam_session(home)
    return {'completed_at': int(time.time()), 'completed_session_id': session}
