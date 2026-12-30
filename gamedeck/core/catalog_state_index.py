"""What the index must follow when the installed state of one game changes in place.

An installation, a removal, a reconciliation with the library change a dozen fields of one game. Beside the game's
own row, four things in the index are derived from those fields: the list of games that are anything else than
« not installed » (`presence`), which game answers for a Store AppID (`store_map` — a vanished game answers only
while installed), the counts of the summary (`meta.info`), and the compact row. `follow` keeps the first three
exact for one game, inside the transaction that rewrites its row (`catalog_index_patch`); the compact row is
rewritten there already.

Two games can share a Store AppID or a Steam AppID: the one that answers for it is then chosen by rank, and the
rank depends on the installed state. Which other game shares it cannot be told without reading them all, so the
index lists these shared identifiers when it is built (`ties`, almost always empty), and a game that has one is
not changed in place: the index is built again, as after any write of the catalogue.

The Steam AppID of a game — the shortcut its installation created — follows too (`appid_map`), when no
other game has it. Its Store AppID does not: that one can make two entries one, and is written to the catalogue.

The tests hold the whole of it by one comparison: after any sequence of
changes made in place, every table of the index equals the one built from scratch.
"""
import json

COUNTED = ('installed', 'install_present', 'install_missing', 'adopted', 'steam_native_linked', 'steam_eligible', 'steam_mapped_shortcuts',
           'excluded_steam', 'stale')
TIES_REVISION = 'r1'


def _number(value):
    try:return int(value or 0)
    except (TypeError, ValueError):return 0


def eligible(g):
    return bool((not g.get('stale') or g.get('installed') or g.get('adopted_shortcut')) and (not g.get('identity_unreliable') or g.get('installed') or g.get('adopted_shortcut')))


def row_counts(g):
    """What one game adds to each count of the summary, in the order of `COUNTED`."""
    wanted = eligible(g)
    return (1 if g.get('installed') else 0, 1 if g.get('install_present') is True else 0, 1 if g.get('installed') and g.get('install_present') is False else 0,
            1 if g.get('adopted_shortcut') or g.get('adopted_external') else 0, 1 if g.get('steam_native_link') else 0, 1 if wanted else 0,
            1 if _number(g.get('steam_appid')) >= 0x80000000 else 0, 0 if wanted else 1, 1 if g.get('stale') else 0)


def answers_for_store(g):
    """Whether a game may answer for its Store AppID: a vanished game only while it is installed."""
    return bool(_number(g.get('store_appid'))) and not (g.get('stale') and not g.get('installed'))


def shared_identifiers(owner, rows):
    """The rows of `ties`."""
    stores, appids = {}, {}
    for game in rows:
        n = _number(game.get('store_appid'))
        if n:stores[n] = stores.get(n, 0) + 1
        aid = _number(game.get('steam_appid'))
        for variant in (owner._appid_variants(aid) if aid else ()):appids[variant] = appids.get(variant, 0) + 1
    return [('store', n) for n, count in stores.items() if count > 1] + [('appid', v) for v, count in appids.items() if count > 1]


def write_ties(owner, con, rows):
    """Called while the index is built, on its connection: the Store AppIDs and the Steam AppID variants that more
    than one game has."""
    con.execute('create table ties(kind text, key integer, primary key(kind, key))')
    con.executemany('insert into ties values(?,?)', shared_identifiers(owner, rows))
    con.execute('insert into meta values(?,?)', ('ties', TIES_REVISION))


def follow(owner, con, ordinal, before, after):
    """Inside the transaction that rewrites a game's row: what else the index derives from its installed state.
    Raises `ValueError` when it cannot be kept exact for this game — the caller rolls back and the index is built
    again."""
    from .catalog_presence_index import not_installed, presence_revision
    meta = dict(con.execute("select key,value from meta where key in ('ties','presence','info')"))
    if meta.get('ties') != TIES_REVISION:raise ValueError('An index without the list of shared identifiers')
    if _number(before.get('store_appid')) != _number(after.get('store_appid')):raise ValueError('The Store page changes: another table')
    store, was, aid = _number(after.get('store_appid')), _number(before.get('steam_appid')), _number(after.get('steam_appid'))
    variants = lambda number: tuple(owner._appid_variants(number)) if number else ()
    shared = ([('store', store)] if store else []) + [('appid', variant) for variant in {*variants(was), *variants(aid)}]
    for kind, key in shared:
        if con.execute('select 1 from ties where kind=? and key=?', (kind, key)).fetchone():raise ValueError('An identifier shared with another game')
    if was != aid:
        # The Steam AppID of the game changes (the shortcut its installation created). The game answers for the
        # new one and no longer for the former — unless another game already answers for it: which of the two would
        # is decided by rank, when the index is built.
        for variant in variants(aid):
            if con.execute('select 1 from appid_map where variant=? and ord<>?', (variant, ordinal)).fetchone():raise ValueError('A Steam AppID another game has')
        con.executemany('delete from appid_map where variant=? and ord=?', [(variant, ordinal) for variant in variants(was)])
        con.executemany('insert or replace into appid_map values(?,?)', [(variant, ordinal) for variant in variants(aid)])
    if meta.get('presence') == presence_revision(owner):
        con.execute('delete from presence where ord=?', (ordinal,))
        if owner._install_state(after) != not_installed(owner):con.execute('insert into presence values(?)', (ordinal,))
    elif 'presence' in meta:raise ValueError('Lists of another revision')
    if store and answers_for_store(before) != answers_for_store(after):
        if answers_for_store(after):con.execute('insert or replace into store_map values(?,?)', (store, ordinal))
        else:con.execute('delete from store_map where store_appid=? and ord=?', (store, ordinal))
    info = json.loads(meta['info']) if meta.get('info') else None
    if not isinstance(info, dict):raise ValueError('No summary')
    for name, was, now in zip(COUNTED, row_counts(before), row_counts(after)):
        if was != now:info[name] = _number(info.get(name)) + now - was
    from .catalog_sqlite import _dumps
    con.execute("update meta set value=? where key='info'", (_dumps(info),))
