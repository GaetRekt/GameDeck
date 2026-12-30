"""The game that holds a release now.

Releases listed by the search were refused by `install_catalog` with « Catalog entry not
found » (Warhammer: Vermintide 2, Craftopia), and Icarus was refused once, then accepted a minute later. A request
names a game by its catalogue id and a release by its provider and id. When the catalogue is written again between
the search and the request (a sync, a merge of two games), the game can be known under another id while the release
is the same; and a caller that keeps only the release's short id (``a95cb92fb74aec8c9bf2`` for
``gsh-Online-Fix.me-rel:a95cb92fb74aec8c9bf2``) has no game id at all.

The catalogue's SQLite index already lists, for every release of every game, its id and aliases (the ``refs`` table
of catalog_presence_index). The game asked for is looked up there when its id is not found: the release decides.
Nothing is guessed: a release held by no game, or an index that is not fresh, leaves the request refused as before.
"""
import re

from .catalog_sqlite import _SQLITE_ERROR

_SHORT = re.compile(r'[0-9a-f]{12,64}')


def holder(owner, provider, source_id):
    """(game id, provider, release id) of the game holding this release — by its id, an alias, or its short id after
    ``rel:`` — or None."""
    sid = str(source_id or '').strip()
    fresh = getattr(owner, '_index_fresh', None)
    if not sid or len(sid) > 512 or not callable(fresh) or not fresh():
        return None
    where, args = ('r.sid=?', [sid])
    if _SHORT.fullmatch(sid):
        where, args = ("(r.sid=? or r.sid like ? escape '!')", [sid, '%rel:' + sid])
    if provider:
        where += ' and r.provider=?'
        args.append(str(provider))
    try:
        with owner._index_connect() as con:
            row = con.execute(f'select g.id, r.provider, r.sid from refs r join games g on g.ord=r.ord where {where} order by r.ord limit 1', args).fetchone()
    except (_SQLITE_ERROR, OSError, AttributeError, UnicodeEncodeError):   # half a character in the id: no release holds it
        return None
    return (str(row[0]), str(row[1] or ''), str(row[2] or '')) if row and row[0] else None


def entry_for_request(catalog, catalog_id, provider, source_id):
    """(entry, catalog id, provider, release id) for an install request: the game asked for, else the one holding the
    release asked for — or, with no release given, the one holding a release whose id was given as the game's."""
    entry = catalog.get(catalog_id)
    if entry:
        return entry, catalog_id, provider, source_id
    found = holder(catalog, provider, source_id) if source_id else holder(catalog, '', catalog_id)
    if not found:
        return None, catalog_id, provider, source_id
    game_id, held_by, sid = found
    entry = catalog.get(game_id)
    if not entry:
        return None, catalog_id, provider, source_id
    # With a release given, its provider and id are kept as asked (an alias stays an alias: choose_source reads both).
    return (entry, game_id, provider, source_id) if source_id else (entry, game_id, held_by, sid)
