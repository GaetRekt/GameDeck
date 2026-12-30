"""What a session changes of a game is kept beside the catalogue.

Leaving a game adds its minutes to the catalogue. Writing one game's minutes was writing the catalogue: on the test
console (15 940 games, 156 MB) the whole file read, then written, then its index built again — ten seconds of
backend at the very moment the player comes back to the library, every other request waiting its turn.

The catalogue file is no longer written for that. What a session changes of a game — time played, last session,
launches that failed in a row — goes to a small file beside it, `catalog.sessions.json`, and into the game's row of
the index (`catalog_index_patch`). Whoever loads the catalogue document gets these values on top of the file's; the
next write of the catalogue carries them, and what the file then holds leaves the small file.

Three rules, each one tested:

* a value is kept until the catalogue file holds it — whoever writes the catalogue, from whatever copy and in
  whatever order, nothing is lost;
* time played and last session only grow, so the larger of the two wins: applying twice changes nothing, and a
  catalogue written meanwhile by an older version of GameDeck is not taken back;
* failed launches do not only grow (a success puts them back to 0), so the larger cannot win: the kept count is
  the one that was recorded last, and stands until the catalogue file holds that very count. A writer that saved
  the catalogue from a copy carrying an earlier count does not put the count back (seen with launches recorded while
  a synchronisation was writing: one failure in three was lost).
"""
import json
import threading

from .store import JsonStore

SCHEMA = 1
GROWING = ('playtime_seconds', 'last_played')
MOST = 100000    # entries read from the file; far above what a library holds — a bound against a file gone wrong


def _number(value):
    try:return max(0, int(value or 0))
    except (TypeError, ValueError, OverflowError):return 0


def sessions_path(catalog):
    """`catalog.sessions.json` beside `catalog.json`; None for a catalogue that has no file (doubles in tests)."""
    path = getattr(getattr(catalog, 'store', None), 'path', None)
    try:return path.with_name(path.stem + '.sessions.json') if path is not None and path.name else None
    except (AttributeError, TypeError, ValueError):return None


def _state(catalog):
    state = catalog.__dict__.get('_sessions')
    if state is None:
        path = sessions_path(catalog)
        state = catalog.__dict__.setdefault('_sessions', {
            'lock': threading.RLock(), 'games': None, 'tally': {'kept': 0, 'settled': 0, 'carried': 0, 'moved': 0},
            'store': JsonStore(path, {'schema': SCHEMA, 'games': {}}) if path is not None else None})
    return state


def _clean(entry):
    """An entry as this module writes it, or None: the file is read back from disk, where anything can be."""
    if not isinstance(entry, dict):return None
    out = {name: _number(entry[name]) for name in GROWING if name in entry and not isinstance(entry[name], bool)}
    if 'launch_failures' in entry and not isinstance(entry['launch_failures'], bool):out['launch_failures'] = _number(entry['launch_failures'])
    return out or None


def _games(state):
    """Caller holds the state's lock. Read once. A file that is not JSON is an empty one (the store sets it aside); one
    that could not be read this time gives nothing and is asked again: `_write` does not write over it."""
    if state['games'] is None:
        games = {}
        if state['store'] is not None:
            try:document = state['store'].load()
            except OSError:return {}
            rows = document.get('games') if isinstance(document, dict) and document.get('schema') == SCHEMA else None
            for key, entry in (rows.items() if isinstance(rows, dict) else ()):
                clean = _clean(entry)
                if isinstance(key, str) and key and clean and len(games) < MOST:games[key] = clean
        state['games'] = games
    return state['games']


def _write(state, games):
    """Caller holds the state's lock. The file first: what is in memory is what the file holds."""
    if state['games'] is None:raise OSError('the kept values could not be read: not written over')
    if state['store'] is not None:state['store'].save({'schema': SCHEMA, 'games': games})
    state['games'] = games


def sessions_state(catalog):
    """For the diagnostic report — counts only: how many games have session values the catalogue file does not hold
    yet, how many times a value was kept since the plugin started, how many left with a write of the catalogue, and
    how many times the index was carried over (`carried`) or left to be built again (`moved`)."""
    try:state = _state(catalog)
    except Exception:return {'games': 0}
    with state['lock']:return {'games': len(_games(state)), **state['tally']}


def kept_for(catalog, catalog_id):
    """A copy of what is kept for a game, or None."""
    state = _state(catalog)
    with state['lock']:
        entry = _games(state).get(str(catalog_id or ''))
        return dict(entry) if entry else None


def apply(entry, row):
    """Put on a game what is kept for it. True when the game changed. Applying twice changes nothing."""
    changed = False
    for name in GROWING:
        if name in entry and entry[name] > _number(row.get(name)):
            row[name] = entry[name]; changed = True
    if 'launch_failures' in entry and row.get('launch_failures') != entry['launch_failures']:
        row['launch_failures'] = entry['launch_failures']; changed = True
    return changed


def held(entry, row):
    """Whether a game, as the catalogue file has it, makes this entry useless."""
    if any(_number(row.get(name)) < entry[name] for name in GROWING if name in entry):return False
    return 'launch_failures' not in entry or _number(row.get('launch_failures')) == entry['launch_failures']


def index_holds(catalog, con):
    """Whether an index found on disk gives, for each game that has values kept beside the catalogue, those values.
    `con`: a connection on that index. One that does not is not the index of what is to be read: the plugin stopped
    between the write of the small file and that of the index."""
    try:state = _state(catalog)
    except Exception:return True
    with state['lock']:todo = dict(_games(state))
    for key, entry in todo.items():
        for raw, in con.execute('select json from games where id=?', (key,)).fetchall():
            try:row = json.loads(raw)
            except ValueError:return False
            if not isinstance(row, dict) or not held(entry, row):return False
    return True


def with_sessions(catalog, rows):
    """The games of a catalogue document just loaded, with what is kept for them. Called for every load of the
    document the service makes: a write of that document then carries the values."""
    state = _state(catalog)
    with state['lock']:
        games = _games(state)
        if not games:return rows
        todo = dict(games)
    for row in rows:
        entry = todo.get(row.get('id')) if isinstance(row, dict) else None
        if entry:apply(entry, row)
    return rows


def settle(catalog, document):
    """After a write of the catalogue file: drop what the file now holds. A game the document does not have keeps
    its entry — it may come back, and its minutes with it."""
    state = _state(catalog)
    with state['lock']:
        games = _games(state)
        rows = document.get('games') if isinstance(document, dict) else None
        if not games or not isinstance(rows, list):return 0
        holds = {}                                   # a catalogue can carry the same game twice: every row must hold the values
        for row in rows:
            key = row.get('id') if isinstance(row, dict) else None
            if key in games:holds[key] = holds.get(key, True) and held(games[key], row)
        done = {key for key, all_hold in holds.items() if all_hold}
        if not done:return 0
        _write(state, {key: entry for key, entry in games.items() if key not in done})
        state['tally']['settled'] += len(done)
    return len(done)


def keep(catalog, catalog_id, row, *, played=0, last_played=None, launch_ok=None):
    """Record what a session or a launch changes of a game and return the fields as they now stand, to be put in
    whatever shows that game. `row`: the game as it is read now. Raises `OSError` when the small file cannot be
    written: nothing was recorded, and the caller may be asked again."""
    key = str(catalog_id or '')
    state = _state(catalog)
    with state['lock']:
        games = dict(_games(state))
        entry = dict(games.get(key) or {})
        fields = {}
        if played or last_played is not None:
            base = max(_number(row.get('playtime_seconds')), entry.get('playtime_seconds', 0))
            fields['playtime_seconds'] = entry['playtime_seconds'] = base + _number(played)
            fields['last_played'] = entry['last_played'] = max(_number(last_played), _number(row.get('last_played')), entry.get('last_played', 0))
        if launch_ok is not None:
            current = entry['launch_failures'] if 'launch_failures' in entry else _number(row.get('launch_failures'))
            fields['launch_failures'] = entry['launch_failures'] = 0 if launch_ok else current + 1
        if not fields:return {}
        games[key] = entry
        _write(state, games)
        state['tally']['kept'] += 1
    return fields


def record(catalog, catalog_id, row, **what):
    """`keep`, then the index and everything that reads the catalogue told of it. Returns the fields as they stand."""
    fields = keep(catalog, catalog_id, row, **what)
    if fields:
        from .catalog_index_patch import carry
        outcome = carry(catalog, catalog_id, fields)
        state = _state(catalog)
        with state['lock']:
            if outcome in state['tally']:state['tally'][outcome] += 1
    return fields
