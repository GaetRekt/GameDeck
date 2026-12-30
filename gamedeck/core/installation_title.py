"""Presentation title for a new install; never rewrite release identity or user names."""
from .catalog_common import release_matches_game


def installation_title(item, catalog=None):
    fallback = item.get('title') or 'Game'
    cid = item.get('catalog_id')
    if not cid or catalog is None:
        return fallback
    try:
        entry = catalog.get(cid)
        if isinstance(entry, dict) and release_matches_game(entry, item):
            title = str(entry.get('title') or '').strip()
            if title:
                return title
    except Exception:
        # Optional display metadata must not turn a successful install into a failure.
        pass
    return fallback


def transfer_presentation(item, entry):
    """Use verified catalogue display data without changing payload/source identity."""
    if not isinstance(entry, dict) or not release_matches_game(entry, item):
        return item
    from .artwork_roles import merge_artwork
    out = dict(item)
    title = str(entry.get('title') or '').strip()
    if title:
        out['display_title'] = title
    try:
        out.update(merge_artwork(entry, item))
    except (TypeError, ValueError, AttributeError):
        pass  # Optional display metadata cannot block an otherwise valid install.
    return out
