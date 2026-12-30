"""The release an automatic update takes, read again from its source with its identity.

The catalogue lists its releases without their source identity (`update_origin._listed_without_identity`): such a
release is enough to *offer* an update, never to start one. Before anything is downloaded, the same release is read
from the game's live list of versions — which carries the identity — and must be the installed game's source exactly.
"""
from ..core.extras import CatalogExtras


async def identified_release(owner, catalog_id, entry, listed, channel):
    """The live release for `listed` when it carries the installed game's source identity; None otherwise."""
    choices = await owner.catalog_release_choices(catalog_id)
    rows = choices.get('items') if isinstance(choices, dict) else None
    wanted = {str(listed.get('id') or ''), *map(str, listed.get('alias_source_ids') or [])} - {''}
    for row in rows if isinstance(rows, list) else []:
        if (isinstance(row, dict) and str(row.get('provider') or '') == str(listed.get('provider') or '') and str(row.get('id') or '') in wanted
                and row.get('source_identity') is not None and CatalogExtras.channel_matches(row, channel) and owner._release_matches_entry(entry, row)):
            return row
    return None
