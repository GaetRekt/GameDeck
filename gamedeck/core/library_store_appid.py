"""Each row of ``get_library`` carries ``store_appid``, the game's App ID in
Steam's store, when GameDeck knows it.

A row's ``steam_appid`` is the id of its non-Steam shortcut (above 2^31), not the store's: SplitDeck's automatic setup
read the store's id from the cover's address instead, and Dungeon of the Endless' ``steam_appid.txt`` gave a wrong one.
The store id comes from the game's catalogue entry (``store_appid``, else its ``steam_appid``, which is the store's in
the catalogue), read once for all rows through the compact Steam projection; a row that has one already keeps it.
"""

MAX_STORE_APPID = 2 ** 31 - 1


def _valid(value):
    try:
        n = int(value or 0)
    except (TypeError, ValueError):
        return 0
    return n if 0 < n <= MAX_STORE_APPID else 0


def _known(catalog, wanted):
    """{catalogue id: Store AppID, 0 without one}. What was answered before is kept for the moment the catalogue has
    no index of its own yet: the library is asked at every start, and does not wait for one, let alone read 352 MB."""
    kept = getattr(catalog, '_library_appids', None) or {}
    host = getattr(catalog, '_apart', None)
    if host is not None and host.wanted() and not catalog._index_current():
        host.prepare()
        return kept
    try:
        found = {str(e.get('id')): (_valid(e.get('store_appid')) or _valid(e.get('steam_appid')))
                 for e in (catalog.steam_projection(wanted) or []) if isinstance(e, dict)}
    except Exception:
        return kept
    try:catalog._library_appids = found
    except AttributeError:pass
    return found


def with_store_appid(rows, catalog):
    """``rows`` with ``store_appid`` added where the catalogue gives one (rows changed are copies)."""
    if not isinstance(rows, list) or catalog is None:
        return rows
    wanted = sorted({str(r.get('catalog_id')) for r in rows if isinstance(r, dict) and r.get('catalog_id') and not _valid(r.get('store_appid'))})
    if not wanted:
        return rows
    found = _known(catalog, wanted)
    if not found:
        return rows
    out = []
    for row in rows:
        appid = found.get(str(row.get('catalog_id') or '')) if isinstance(row, dict) and not _valid(row.get('store_appid')) else 0
        out.append({**row, 'store_appid': appid} if appid else row)
    return out


def library_rows(app):
    """``get_library``'s rows: the library as shown, each with its store App ID when the catalogue gives one."""
    return with_store_appid(app.library.shown(), getattr(app, 'catalog', None))


__all__ = ['library_rows', 'with_store_appid']
