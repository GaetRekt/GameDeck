"""What the start-up reconciliation needs of each game, kept in the catalogue's SQLite index.

After every start the installed state the catalogue holds is compared with the library: is every game the library
has marked installed in the catalogue, and no other? The comparison read every game in full from the index — 156 MB
of JSON for 15 940 games on a console, 1.9 to 2 s of backend processor, at the moment the interface opens
its first pages — to find, almost always, that nothing changed.

A game the library does not hold can only be « changed » if the catalogue does not hold it as plainly not
installed. So the index keeps two short lists, written when it is built:

- the games whose installed state is anything else than « not installed » (a dozen on a console);
- for every release of every game, the reference the library names a game by (source, release id, its aliases).

The reconciliation then looks only at the games of the first list and at the ones the library points to, each read
in full and compared exactly as before. Every other game is unchanged by construction.
"""
import hashlib
import json

from .catalog_sqlite import MISS, INDEX_SCHEMA, _SQLITE_ERROR, file_key
from .runtime_metrics import count, span


def not_installed(owner):
    """The installed state of a game the library does not hold, as the reconciliation writes it."""
    row = {}
    owner._apply_installed(row, None)
    return owner._install_state(row)


def presence_revision(owner):
    """What the stored lists depend on: the fields compared and the state « not installed »."""
    text = json.dumps([list(owner._INSTALL_STATE_KEYS), list(not_installed(owner)), 'r1'], default=str)
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def _storable(text):
    """A reference as the table keeps it: a text SQLite cannot take (a lone surrogate) is kept as its escape, on
    both sides of the comparison."""
    return text.encode('utf-8', 'backslashreplace').decode('utf-8') if isinstance(text, str) else text


def _references(game):
    for src in game.get('sources') or []:
        if not isinstance(src, dict):continue
        for sid in [str(src.get('id') or ''), *[str(a or '') for a in (src.get('alias_source_ids') or [])]]:
            if sid:yield _storable(src.get('provider')), _storable(sid)


def reference_rows(games):
    """The rows of `refs` for these (ordinal, game)."""
    return ((provider if isinstance(provider, str) else None, sid, i) for i, game in games for provider, sid in _references(game))


def write_presence(owner, con, rows):
    """Called while the index is built, on its connection."""
    plain = not_installed(owner)
    con.execute('create table presence(ord integer primary key)')
    con.execute('create table refs(provider, sid text, ord integer)')
    con.executemany('insert into presence values(?)', ((i,) for i, game in enumerate(rows) if owner._install_state(game) != plain))
    con.executemany('insert into refs values(?,?,?)', reference_rows(enumerate(rows)))
    con.execute('create index refs_key on refs(sid, provider)')
    con.execute('insert into meta values(?,?)', ('presence', presence_revision(owner)))


def games_to_compare(owner, library):
    """(key, games, total): the games whose installed state can differ from what the library says — each read in
    full, in the order of the catalogue — and how many games the catalogue holds. MISS when the index has no such
    lists: the caller reads every game, as before."""
    key = owner._index_fresh()
    if not key:return MISS
    try:
        with owner._index_connect() as con:
            con.execute('BEGIN')
            meta = dict(con.execute("select key,value from meta where key in ('file_key','schema','presence')"))
            if meta.get('file_key') != key or meta.get('schema') != INDEX_SCHEMA:return MISS
            if meta.get('presence') != presence_revision(owner):return MISS
            with span('catalog.presence_index', memory=True):
                wanted = {ordinal for (ordinal,) in con.execute('select ord from presence')}
                for game in library:
                    if game.get('catalog_id'):
                        wanted.update(ordinal for (ordinal,) in con.execute('select ord from games where id=?', (str(game['catalog_id']),)))
                    provider, sid = _storable(game.get('catalog_provider')), _storable(str(game.get('catalog_source_id')))
                    if sid and isinstance(provider, str):
                        wanted.update(ordinal for (ordinal,) in con.execute('select ord from refs where sid=? and provider=?', (sid, provider)))
                    elif sid and provider is None:
                        wanted.update(ordinal for (ordinal,) in con.execute('select ord from refs where sid=? and provider is null', (sid,)))
                    elif sid:return MISS   # a library row naming its source by something else than a text: read everything
                games = []
                for ordinal in sorted(wanted):
                    found = con.execute('select json from games where ord=?', (ordinal,)).fetchone()
                    game = json.loads(found[0]) if found else None
                    if not isinstance(game, dict):raise ValueError('Invalid index row')
                    games.append(game)
                total = con.execute('select count(*) from games').fetchone()[0]
            if file_key(owner.store.path) != key:return MISS
        count('catalog.presence_index.compared', len(games))
        return key, games, total
    except (ValueError, TypeError, OSError, _SQLITE_ERROR):
        count('catalog.presence_index.fallback')
        return MISS
