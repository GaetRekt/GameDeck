"""Compact in-memory GameSourceHub provider rows.

A provider keeps its whole normalised snapshot in memory between synchronisations.  A
GameSourceHub row carries ~72 keys, about 40 of which are empty for a compact-index
release (no description, links, screenshots, languages…).  A CPython dict of 72 keys
uses a 128-slot table, one of at most 42 keys a 64-slot table: dropping the empty
optional fields halves each row (~200 MiB for a 130 000-release snapshot).

Readers use ``row.get(...)``; :func:`gamesourcehub.GameSourceHubMixin._gsh_base`
restores the historical empty defaults for install-method variants.
"""
from ..core.genre_names import genres as genres_only   # what a row keeps of its genres: those that are genres

ROW_OPTIONAL = {
    'bonus_evidence': dict, 'version_display': dict, 'date_evidence': dict,
    'installer_hints': dict, 'artwork_meta': dict, 'genres': list, 'developers': list, 'publishers': list, 'screenshots': list, 'external_ids': dict, 'igdb_id': str,
    'size_text': str, 'upload_date': str, 'filename_hint': str, 'tags': list, 'transport_fingerprint': str, 'page_url': str,
    'release_store': str, 'emulator': str, 'languages': list, 'dlcs': list, 'bonuses': list, 'release_group': str,
    'play_via': list, 'platforms': list, 'release_date': str, 'published_at': str, 'updated_at': str, 'scraped_at': str,
    'capability': str, 'hydra_date': str, 'hydra_date_kind': str, 'source_added_at': str, 'source_extra': dict,
    'canonical_game_id': str, 'canonical_title': str, 'display_title':str, 'release_id': str, 'catalog_identity': str,
    'identity_match_method': str, 'source_id': str, 'download_summary': dict, 'download_readiness': str,
    'runtime_resolver_type': str, 'runtime_resolver_endpoint': str, 'runtime_resolver_id': str, 'runtime_resolver_status': str, 'runtime_resolver_reason': str, 'download_packages': list, 'download_package_contract': str, 'download_options_summary': dict, 'hydra43_uri_groups': bool, 'hydra43_group_count': int, 'hydra43_complete_method_count': int, '_gsh_rich':dict,
    'release_variant':str, 'hypervisor_provider':str, 'hypervisor_cpu_support':list, 'hypervisor_guide_url':str, 'launch_requirements':dict,
}


def compact_row(row):
    """Drop optional fields that are empty (``''``, ``[]``, ``{}``) from ``row`` in place."""
    for key in ROW_OPTIONAL:
        value = row.get(key)
        if value == '' or value == [] or value == {}:
            del row[key]
    return row


def row_value(row, key):
    """``row[key]`` with the historical empty default for compacted optional fields."""
    if key in row or key not in ROW_OPTIONAL:
        return row.get(key)
    return ROW_OPTIONAL[key]()


__all__ = ['ROW_OPTIONAL', 'compact_row', 'row_value', 'genres_only']
