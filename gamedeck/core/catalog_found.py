"""What a sheet finds of a game is kept beside the catalogue.

Opening the sheet of a game the catalogue has no genres or description for asks the services, and what they answer
is shown at once and written later, for several sheets in one write (`catalog_metadata_deferred`). That write was
still a write of the catalogue: on a console (15 940 games, 156 MB) the whole file read, then written, then
its index built again — ten seconds and 780 MB of backend, at a quiet moment.

When what was found changes nothing of a game but its metadata — genres, description, dates, studios: the
`enrichment` of its row — the catalogue file is not written for it. The new value goes to a small file beside it,
`catalog.found.json`, and into the game's rows of the index (`catalog_index_patch`). Whoever loads the catalogue
document gets it; the next write of the catalogue carries it, and what the file then holds leaves the small file. It
also survives a restart, which what waited in memory did not.

What can make two entries one (a Store AppID, a SteamGridDB identity), rename a game or bind it to another Store
page is written to the catalogue itself, as before: `beside` answers None and its caller writes. So are pictures:
a game's row in the index is the row as it is read, with Steam's own pictures added to it, not the row of the file
— what a picture replaces there cannot be told from the index alone (nine games in ten of have a
Store page, and the services then find no picture to add).

One rule, tested: a value is kept with the print of what the catalogue file had in its place. It is given to a
game only while the file still has that — a writer that changed it since knows better, and the value is dropped;
and it is dropped when the file holds the value itself. A writer that saved the catalogue from a copy loaded
before the value was kept does neither, and loses nothing. Nor does one whose copy was loaded while an
earlier value was kept for the same field — the file then holds that earlier value, whose print is kept too.

The Steam AppID an installation gives a game is kept here as well (`note`, `KEPT`): the library forgets it
with the game, the catalogue must not. Its writers — a binding cleared, a batch, an adoption — say so when they
write it to the catalogue itself (`forget`): the file may then hold again what it held before the value was kept.
"""
import hashlib
import json
import threading

from .catalog_common import _jcopy, _locked
from .store import JsonStore

SCHEMA = 1
BESIDE = frozenset(('enrichment',))   # what a sheet may change of a game without the catalogue being written
KEPT = BESIDE | frozenset(('steam_appid',))   # what the small file may hold: also the Steam AppID an installation gives (`note`)
MOST = 256                  # games kept; with more, the catalogue is written and the small file emptied
MOST_BYTES = 4 * 1024 * 1024
ABSENT = '-'                # the print of a field the game does not have


def found_path(catalog):
    """`catalog.found.json` beside `catalog.json`; None for a catalogue that has no file (doubles in tests)."""
    path = getattr(getattr(catalog, 'store', None), 'path', None)
    try:return path.with_name(path.stem + '.found.json') if path is not None and path.name else None
    except (AttributeError, TypeError, ValueError):return None


def print_of(row, name):
    """What tells one value of a field from another, short enough to be kept with each value."""
    if not isinstance(row, dict) or name not in row:return ABSENT
    return hashlib.sha256(json.dumps(row[name], sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode('utf-8', 'backslashreplace')).hexdigest()[:32]


def _state(catalog):
    state = catalog.__dict__.get('_found')
    if state is None:
        path = found_path(catalog)
        state = catalog.__dict__.setdefault('_found', {
            'lock': threading.RLock(), 'games': None, 'tally': {'kept': 0, 'settled': 0, 'carried': 0, 'moved': 0, 'written': 0},
            'store': JsonStore(path, {'schema': SCHEMA, 'games': {}}) if path is not None else None})
    return state


def _clean(entry):
    """An entry as this module writes it, or None: the file is read back from disk, where anything can be."""
    if not isinstance(entry, dict):return None
    out = {name: {'base': kept['base'], 'value': kept['value'], **_former(kept)} for name, kept in entry.items()
           if name in KEPT and isinstance(kept, dict) and isinstance(kept.get('base'), str) and 'value' in kept}
    return out or None


def _former(kept, value=ABSENT):
    """The prints of the values kept before this one for the same field, with `value`'s when one is given:
    a writer that saved the catalogue from a copy loaded while one of them was the value kept wrote *that* to the
    file — which is not « a writer changed it since ». The last eight."""
    former = [x for x in (kept.get('former') or []) if isinstance(x, str)] if isinstance(kept.get('former'), list) else []
    if value is not ABSENT:former = [x for x in former if x != value] + [value]
    return {'former': former[-8:]} if former else {}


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
    if state['store'] is not None and state.get('aside') is None:state['store'].save({'schema': SCHEMA, 'games': games})   # `aside`: see `forget`
    state['games'] = games


def found_state(catalog):
    """For the diagnostic report — counts only: how many games have values the catalogue file does not hold yet, how
    many were kept since the plugin started, how many left with a write of the catalogue, how many times the index
    was carried over (`carried`) or left to be built again (`moved`), and how many times what a sheet found had to be
    written to the catalogue itself (`written`)."""
    try:state = _state(catalog)
    except Exception:return {'games': 0}
    with state['lock']:return {'games': len(_games(state)), **state['tally'], **({'written_for': dict(state['why'])} if state.get('why') else {})}


def kept_for(catalog, catalog_id):
    """A copy of what is kept for a game, or None."""
    state = _state(catalog)
    with state['lock']:
        entry = _games(state).get(str(catalog_id or ''))
        return _jcopy(entry) if entry else None


def waits(kept, row, name):
    """Whether a game, as it is read, lacks a kept value it should have: the file still has what the value was found
    for, and not the value."""
    return row.get(name) != kept['value'] and print_of(row, name) in (kept['base'], *(kept.get('former') or ()))


def apply(entry, row):
    """Put on a game what is kept for it. True when the game changed. Applying twice changes nothing."""
    changed = False
    for name, kept in entry.items():
        if waits(kept, row, name):
            row[name] = _jcopy(kept['value']); changed = True
    return changed


def index_gives(catalog, con):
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
            if not isinstance(row, dict) or any(waits(kept, row, name) for name, kept in entry.items()):return False
    return True


def with_found(catalog, rows):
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
    """After a write of the catalogue file: drop the values the file now holds, and the ones found for something
    the file no longer has. A game the document does not have keeps its entry — it may come back."""
    state = _state(catalog)
    with state['lock']:
        games = _games(state)
        rows = document.get('games') if isinstance(document, dict) else None
        if not games or not isinstance(rows, list):return 0
        still = {}                                   # a catalogue can carry the same game twice: no row may wait
        for row in rows:
            key = row.get('id') if isinstance(row, dict) else None
            if key in games:still.setdefault(key, set()).update(name for name, kept in games[key].items() if waits(kept, row, name))
        left, done = {}, 0
        for key, entry in games.items():
            if key not in still:left[key] = entry; continue
            rest = {name: kept for name, kept in entry.items() if name in still[key]}
            if rest:left[key] = rest
            done += len(entry) - len(rest)
        if not done:return 0
        _write(state, left)
        state['tally']['settled'] += done
    return done


def beside(catalog, patches):
    """Keep beside the catalogue what `patches` ({id: [patch…]}, as `apply_metadata_batch` takes them) change of
    their games, and put it in the index. Returns what `apply_metadata_batch` would answer — or None when these
    patches must be written to the catalogue itself: one of them changes more than the metadata of a game, there is
    no index to put them in, or the small file is full or cannot be written. Nothing was done then. As any write of
    the catalogue, it is not begun while the plugin stops (`_locked`)."""
    return _locked(_beside)(catalog, patches)


def _beside(catalog, patches):
    from .catalog_index_patch import carry_many
    from .catalog_sqlite import MISS
    store, state = catalog.store, _state(catalog)
    with store.lock:
        if state['store'] is None:return _refused(state, 'no-file')
        try:rows = catalog.index_get_many([str(key) for key in patches])      # MISS without an index of the file as it is
        except (OSError, TypeError, ValueError):return _refused(state, 'index-error')
        if rows is MISS:return _refused(state, 'no-index')
        changes, bases = {}, {}
        for key, found in patches.items():
            row = rows.get(str(key))
            if row is None:continue                   # the game left the catalogue: nothing to write for it
            new = _jcopy(row)
            for patch in (found if isinstance(found, list) else [found]):catalog._apply_metadata_patch(new, _jcopy(dict(patch or {})))
            names = {name for name in new if name not in row or new[name] != row[name]}
            if not names:continue
            if not names <= BESIDE or set(row) - set(new):return _refused(state, 'fields:' + ','.join(sorted((names - BESIDE) | {'-' + n for n in set(row) - set(new)}))[:120])
            changes[str(key)] = {name: new[name] for name in names}
            bases[str(key)] = {name: print_of(row, name) for name in names}
        answer = {'ok': True, 'updated': len(changes), 'beside': True, 'merged': 0, 'migrations': {}, 'canonical_ids': []}
        if not changes:return answer
        with state['lock']:
            games = dict(_games(state))
            for key, fields in changes.items():
                entry = dict(games.get(key) or {})
                # A value kept again for a field keeps the print of what the *file* has: the index row it was
                # computed from already carried the value kept before.
                for name, value in fields.items():
                    before = entry.get(name)
                    entry[name] = {'base': before['base'], 'value': value, **_former(before, print_of({name: before['value']}, name))} if before else {'base': bases[key][name], 'value': value}
                games[key] = entry
            if len(games) > MOST or len(json.dumps(games, ensure_ascii=False).encode('utf-8', 'backslashreplace')) > MOST_BYTES:return _refused(state, 'full')
            try:_write(state, games)
            except OSError:return _refused(state, 'io')
            state['tally']['kept'] += len(changes)
        outcome = carry_many(catalog, changes)
        with state['lock']:
            if outcome in state['tally']:state['tally'][outcome] += 1
        return answer


def note(catalog, catalog_id, row, fields):
    """Keep beside the catalogue `fields` of one game — names of `KEPT` — found for `row`, the game as the index gives
    it. Only the small file is written: the caller puts the values in the index, in the transaction that keeps what
    the index derives from them (`catalog_installs.change_in_place`). False when they must be written to the
    catalogue itself: there is no small file, it is full, or it cannot be written. Nothing was done then."""
    state = _state(catalog)
    if state['store'] is None or not fields or not set(fields) <= KEPT:return False
    with state['lock']:
        games = dict(_games(state))
        entry = dict(games.get(str(catalog_id)) or {})
        for name, value in fields.items():
            before = entry.get(name)
            entry[name] = {'base': before['base'], 'value': _jcopy(value), **_former(before, print_of({name: before['value']}, name))} if before else {'base': print_of(row, name), 'value': _jcopy(value)}
        games[str(catalog_id)] = entry
        full = len(games) > MOST or len(json.dumps(games, ensure_ascii=False).encode('utf-8', 'backslashreplace')) > MOST_BYTES
        try:
            if not full:_write(state, games)
        except OSError:full = True
        if full:
            state['tally']['written'] += 1
            return False
        state['tally']['kept'] += 1
    return True


def forget(catalog, ids, names=('steam_appid',)):
    """A writer has just written these fields of these games to the catalogue itself: what was kept beside for them
    is no longer the value — even when the file again holds what it held before the value was kept (a binding
    cleared: back to nothing), which `settle` cannot tell from a writer that did not see the value. Returns how
    many values were dropped. While the new catalogue is only being prepared (`catalog_publication`: `aside` is a
    list) this is noted there and nothing is written — the file in use still needs them."""
    state, wanted = _state(catalog), {str(key) for key in ids or ()}
    with state['lock']:
        if state.get('aside') is not None:state['aside'].append((sorted(wanted), tuple(names)))
        games = _games(state)
        left, done = {}, 0
        for key, entry in games.items():
            rest = {name: kept for name, kept in entry.items() if key not in wanted or name not in names}
            done += len(entry) - len(rest)
            if rest:left[key] = rest
        if done:
            try:_write(state, left)
            except OSError:return 0
        return done


def _refused(state, why='other'):
    """And why — the field names that are not metadata, or what was missing. A write of the catalogue costs
    5 s and 530 MB on a console; the diagnostic now says what forced it."""
    with state['lock']:
        state['tally']['written'] += 1
        whys = state.setdefault('why', {}); whys[why] = whys.get(why, 0) + 1
        if len(whys) > 24:whys.pop(next(iter(whys)))
    return None
