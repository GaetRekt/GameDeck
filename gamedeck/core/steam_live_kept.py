"""What Steam's store said of a game's number, kept twelve hours in memory and on disk (steam_live_number)."""
import json
import threading
import time
from pathlib import Path

from .steam_live_names import plain

KEEP_S = 12 * 3600       # an answer kept that long
MOST = 2000              # answers kept
RULE = 2                 # what decides an answer: of an earlier rule, only those whose two names are the same are kept

_lock = threading.Lock()
_cache = {}              # (number, title, language, country): (read at, answer or None)
_file = [None, False]    # where the answers are kept, and whether they were read from there


def keep_in(path):
    """Where the answers are kept between two runs of the plugin."""
    with _lock:
        if _file[0] != path:
            _file[:] = [path, False]


def _stored(value):
    return (isinstance(value, dict) and isinstance(value.get('app'), int) and 0 <= value['app'] < 0x80000000 and isinstance(value.get('name'), str)
            and isinstance(value.get('genres'), list) and all(isinstance(g, str) for g in value['genres']))


def _read_file(clock):
    """The answers of the earlier runs, once. Caller holds the lock."""
    path, read = _file
    if path is None or read:
        return
    _file[1] = True
    try:
        doc = json.loads(Path(path).read_text(encoding='utf-8'))
        rows, earlier = doc['answers'], doc.get('rule') != RULE
        for number, title, language, cc, at, value in rows[-MOST:]:
            key = (int(number), str(title), str(language), str(cc))
            if earlier and (not isinstance(value, dict) or plain(value.get('name')) != key[1]):
                continue
            if key not in _cache and _stored(value) and 0 <= clock - float(at) < KEEP_S:
                _cache[key] = (float(at), value)
    except (OSError, ValueError, TypeError, KeyError):
        pass


def _write_file():
    with _lock:
        path = _file[0]
        rows = [[*key, at, value] for key, (at, value) in _cache.items() if value is not None] if path else []
    if not path:
        return
    try:
        from .atomic_io import take_folder_owner
        from .user_context import safe_write_text
        safe_write_text(Path(path), json.dumps({'rule': RULE, 'answers': rows}, ensure_ascii=False), 0o600)
        take_folder_owner(Path(path))
    except OSError:
        pass   # asked again after the next start


def _keep(key, at, value):
    with _lock:
        _cache.pop(key, None)
        while len(_cache) >= MOST:
            _cache.pop(next(iter(_cache)))   # the oldest
        _cache[key] = (at, value)


def together(work, count, until):
    """``work`` run by ``count`` threads, this one among them; the others are left ten seconds past ``until`` at most."""
    crew = [threading.Thread(target=work, daemon=True, name='gamedeck-steam-live') for _ in range(count - 1)]
    for thread in crew:
        thread.start()
    work()
    for thread in crew:
        thread.join(max(0.0, until - time.monotonic()) + 10)
