"""Exact existing canonical bindings; never invent IDs or match by title alone."""
import re
from .catalog_index_projection import reduce_index
from .catalog_sqlite import MISS


def igdb_binding_matches(row, canonical):
    if not isinstance(row, dict) or row.get('identity_ambiguous') or row.get('identity_unreliable'):return False
    if row.get('stale') and not row.get('installed'):return False
    for key in ('canonical_game_id', 'catalog_identity'):
        if row.get(key) and row[key] != canonical:return False
    ids = {source.get('canonical_game_id') for source in (row.get('sources') or [])
           if isinstance(source, dict) and source.get('manifest_schema') in {'gamesourcehub-index-v1', 'gamesourcehub-manifest-v1'}}
    return ids == {canonical}


def existing_discovery_entry(catalog, canonical):
    if not re.fullmatch(r'(?:pc:igdb:[1-9][0-9]{0,11}|pc:title:[a-f0-9]{16})', canonical):return None
    def accept(found, row):
        if igdb_binding_matches(row, canonical) and row.get('id') and row['id'] not in found and len(found) < 2:
            found.append(row['id'])
    with catalog.store.lock:
        version = catalog._file_identity()
        found = []
        indexed = reduce_index(catalog, found, accept, project=False)
        if indexed is MISS:
            for row in catalog._read_cache()['rows']:accept(found, row)
        if len(found) != 1 or version != catalog._file_identity():return None
        row = catalog.get(found[0])
        return row if igdb_binding_matches(row, canonical) and version == catalog._file_identity() else None

