"""What the files of a release are for, remembered from the lists of releases read at their source.

The catalogue lists a release with the platforms of its *game* mixed with its own: measured on a console, 16 releases out of 61 begin that list with a system their files are not for, and the Linux and the Windows
release of one source can carry the very same list. Only the list of a game's versions, read at the source when a
version is chosen, an installation asked or an update confirmed, says what a release's files are for
(``payload_platforms``). What it says is kept here by release, in a small file, so that the catalogue can tell later
that the Windows release is not the update of the Linux game.
"""
import threading

from .store import JsonStore

SCHEMA = 1
MOST = 20000
SYSTEMS = {'windows': 'windows', 'linux': 'linux', 'macos': 'macos', 'mac': 'macos', 'osx': 'macos', 'mac os': 'macos'}
_lock = threading.RLock()
_state = {'store': None, 'known': None}


def systems(values):
    """The operating systems a list names. « PC » and the consoles say nothing here."""
    if not isinstance(values, list):
        return set()
    return {SYSTEMS[key] for key in (str(value).strip().casefold() for value in values if isinstance(value, str)) if key in SYSTEMS}


def configure(path):
    """The file the memory is kept in; None keeps it in memory only (tests, a backend without a settings folder)."""
    with _lock:
        _state['store'] = JsonStore(path, {'schema': SCHEMA, 'releases': {}}) if path else None
        _state['known'] = None


def _key(provider, release):
    provider, release = str(provider or '').strip(), str(release or '').strip()
    return f'{provider}|{release}' if provider and release else ''


def _known():
    """Caller holds the lock. Read once. A file that is not JSON is an empty one (the store sets it aside); one that
    could not be read this time gives nothing and is asked again: `_keep` does not write over it."""
    if _state['known'] is None:
        known = {}
        if _state['store'] is not None:
            try:
                document = _state['store'].load()
            except OSError:
                return {}
            rows = document.get('releases') if isinstance(document, dict) and document.get('schema') == SCHEMA else None
            for key, names in (rows.items() if isinstance(rows, dict) else ()):
                if isinstance(key, str) and key and isinstance(names, list) and len(known) < MOST:
                    known[key] = sorted(systems(names))
        _state['known'] = known
    return _state['known']


def _keep(known, changes):
    for key, names in changes.items():
        if key not in known and len(known) >= MOST:
            del known[next(iter(known))]
        known[key] = names
    if changes and _state['store'] is not None and _state['known'] is known:
        try:
            _state['store'].save({'schema': SCHEMA, 'releases': known})
        except OSError:
            pass
    return len(changes)


def remember(rows):
    """Keep what releases read at their source say of their own files. Returns how many were new or changed."""
    with _lock:
        known, changes = _known(), {}
        for row in rows if isinstance(rows, list) else ():
            if not isinstance(row, dict) or not isinstance(row.get('payload_platforms'), list):
                continue
            key, names = _key(row.get('provider'), row.get('id')), sorted(systems(row['payload_platforms']))
            if key and known.get(key) != names:
                changes[key] = names
        return _keep(known, changes)


def remember_if_unknown(provider, release, names):
    """The system an installed game runs on, for the release it came from, when no source said anything of it."""
    with _lock:
        known, key = _known(), _key(provider, release)
        names = sorted(name for name in names if name in SYSTEMS.values())
        return _keep(known, {key: names}) if key and names and not known.get(key) else 0


def remembered(provider, release):
    with _lock:
        return set(_known().get(_key(provider, release)) or ())
