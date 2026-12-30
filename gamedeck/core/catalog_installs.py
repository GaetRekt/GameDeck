"""The installed state of a game follows the library without the catalogue being written.

Whether a game is installed, in which version, from which release, present on its disk or not: the library records
it, and the catalogue repeats it on the game's row so that every list can show it. Repeating it was writing the
catalogue: a removal, a reconciliation after a disk came back, an update installed — each read 156 MB, wrote them
and built the index again on a console.

The library stays the record. What the catalogue repeats of it is no longer taken from the catalogue *file*:

* whoever loads the catalogue document gets the installed state the library says (`with_library`) — the file may
  say anything, and any write of the catalogue then carries what the library says;
* a change of that state rewrites the game's row in the index, in place, with what the index derives from it
  (`catalog_index_patch`, `catalog_state_index`). When that cannot be done for this game the index no longer
  matches the file and is built again, from a document the library was put on: slower, never wrong.

Nothing is kept beside the catalogue for it: there is nothing the library does not already say. A Steam AppID given
to a game by its installation is another matter — the library forgets it with the game, the catalogue must not.
Formerly a change that gave one wrote the catalogue; it is kept beside the catalogue with what the
sheets find (`catalog_found.note`), and the index follows it (`catalog_state_index.follow`).

One rule keeps every reader in agreement: **a change is made in place only when it is exactly what a load of the
catalogue would say from the library.** Telling the catalogue of an installation (`told_installed`) brings the row
to what the library says, whatever game it is told. What is seen of the game's files at that moment
(`record_presence`) is therefore recorded on the library's row first: a row just added says nothing of it, and the
catalogue would say « unknown » at its next load.
"""
from .catalog_common import _jcopy
from .catalog_index_patch import REMOVED, carry_many
from .catalog_sqlite import MISS


def with_library(catalog, rows):
    """The games of a catalogue document just loaded, with the installed state the library says. As the
    reconciliation of every game does (`_reconcile_all_locked`), on every load: a document is never behind the
    library, whatever its file says."""
    library = getattr(catalog, 'library', None)
    try:installed = library.list() if library is not None else None
    except Exception:installed = None
    if installed is None or not rows:return rows
    find = catalog._library_lookup(installed)
    for game in rows:
        if isinstance(game, dict):catalog._apply_installed(game, find(game.get('id'), game.get('sources') or []))
    return rows


def _number(value):
    try:return int(value or 0)
    except (TypeError, ValueError):return 0


def difference(row, new):
    """The fields that make `new` of `row`: the ones to put, and the ones to take away."""
    fields = {name: value for name, value in new.items() if name not in row or row[name] != value}
    fields.update({name: REMOVED for name in row if name not in new})
    return fields


def record_presence(catalog, game, presence):
    """What is seen of a game's files when the catalogue is told it is installed, recorded on its library row when
    the row says otherwise — as the library does by itself at each start (`Library.refresh_presence`)."""
    try:
        held = catalog.library.get(game.get('id'))
        if isinstance(held, dict) and any(held.get(name) != value for name, value in presence.items() if name != 'install_checked_at'):
            catalog.library.merge(held['id'], presence)
    except Exception:pass


def told_installed(catalog, catalog_id, game):
    """The catalogue is told a game is installed (`mark_installed`). What is seen now of the game's files is recorded
    in the library; what is returned brings a row of that catalogue game to what the library says — plus the Steam
    AppID its installation gave the game, the one thing here the library does not keep for the catalogue. Whatever
    `game` says beside that, the catalogue says what the library says: as when it is loaded."""
    from .installation_presence import installation_presence
    record_presence(catalog, game, installation_presence(game, home=getattr(catalog.library, 'home', None)))

    def says(row):
        catalog._apply_installed(row, catalog._library_for(catalog_id, row.get('sources') or []))
        if game.get('steam_appid'):row['steam_appid'] = game['steam_appid']
    return says


def change_in_place(catalog, catalog_id, apply):
    """Apply a change of installed state to a game without writing the catalogue. `apply(row)` modifies a row in
    place. Returns the game as it now is — or None when the catalogue must be written as before: there is no index
    of the catalogue as it is, the change gives the game another Steam AppID, or it is not what a load of the
    catalogue would say from the library."""
    with catalog.store.lock:
        row = catalog.index_get(str(catalog_id));indexed = row is not MISS
        if not indexed:
            # No index of the catalogue as it is — the row the service reads from its file. The change is
            # carried all the same: the file is given a new date, so that nothing kept for its former identity (the
            # summaries, the compact rows) goes on saying the former state. Formerly this case returned None and
            # the callers that write nothing (`reconcile`) left those summaries as they were.
            try:held = catalog._read_cache();row = catalog._ensure_id_index(held).get(str(catalog_id))
            except Exception:row = None
        if not isinstance(row, dict):return None
        new = _jcopy(row)
        apply(new)
        if _number(new.get('store_appid')) != _number(row.get('store_appid')):return None
        loaded = _jcopy(row)
        catalog._apply_installed(loaded, catalog._library_lookup(catalog.library.list())(loaded.get('id'), loaded.get('sources') or []))   # as `with_library`
        if catalog._install_state(loaded) != catalog._install_state(new):return None
        fields = difference(row, new)
        # A Steam AppID is not something the library keeps for the catalogue. It is kept beside the catalogue
        # (`catalog.found.json`) before the index is given it; when it cannot be, the catalogue is written as before.
        if 'steam_appid' in fields:
            from .catalog_found import note
            # Without an index the catalogue is written for it, as before: nothing shows afterwards that an index
            # found on disk lacks the value (`catalog_found.index_gives` reads the index).
            if not indexed or fields['steam_appid'] is REMOVED or not note(catalog, str(catalog_id), row, {'steam_appid': fields['steam_appid']}):return None
        if fields and carry_many(catalog, {str(catalog_id): fields}, installs=True) == 'none':return None
        return new


def changes_in_place(catalog, changes):
    """Several games at once ({id: fields as `difference` gives them}) — the reconciliation at start-up. 'carried'
    when their rows of the index were changed in place, 'moved' when the index is built again instead, None when
    the catalogue must be dealt with as before (nothing to change, or no catalogue file)."""
    with catalog.store.lock:
        done = carry_many(catalog, changes, installs=True) if changes else 'none'
        return None if done == 'none' else done


def behind(catalog):
    """What the service keeps of an earlier reading of the catalogue and no longer says what the library says:
    ('index', {id: fields}) for the games of the index, or ('held', {id: fields}) for the parsed catalogue the
    service holds when there is no index of the catalogue as it is. A catalogue read from its file is never behind."""
    from .catalog_index_projection import reduce_index
    from .catalog_presence_index import games_to_compare
    library = catalog.library.list()
    find, changes = catalog._library_lookup(library), {}

    def accept(_state, row):
        trial = dict(row)
        catalog._apply_installed(trial, find(row.get('id'), row.get('sources') or []))
        if catalog._install_state(row) != catalog._install_state(trial):changes[str(row.get('id') or '')] = difference(row, trial)
    listed = games_to_compare(catalog, library)       # The games that can differ; MISS without the index's lists
    if listed is not MISS:
        for row in listed[1]:accept(None, row)
        return 'index', changes
    if reduce_index(catalog, {}, accept, project=False) is not MISS:return 'index', changes
    changes.clear()
    for row in (getattr(catalog, '_rc', None) or {}).get('rows') or []:accept(None, row)
    return 'held', changes


def follow_library(catalog):
    """Make what the service keeps of the catalogue say what the library says, for every game — the catalogue file
    is not written. The games of the index are changed in place (or the index built again); a parsed catalogue held
    without an index is let go, and read again from its file by whoever needs it. Caller holds the catalogue's locks."""
    kind, changes = behind(catalog)
    if not changes:return 0
    # With an index its rows are changed in place; without one the parsed catalogue the service holds is given the
    # changes. Either way the file gets a new date: what is kept for its identity looks again.
    carry_many(catalog, changes, installs=True)
    return len(changes)

