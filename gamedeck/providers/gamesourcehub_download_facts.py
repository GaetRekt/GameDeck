"""Keep release facts omitted by the small download envelope; transport stays authoritative."""
from .gsh_payload_platforms import apply_payload_platforms
from .gsh_language_evidence import language_projection

def preserve_release_facts(hint, document, row):
    from .gsh_presentation_evidence import preserve_presentation
    preserve_presentation(hint, document, row)
    groups = {
        'dates': ('upload_date', 'hydra_date', 'hydra_date_kind', 'published_at', 'updated_at', 'source_added_at', 'scraped_at'),
        'presentation': ('release_title', 'release_store', 'release_group', 'play_via', 'platforms', 'coop', 'multiplayer',
                         'has_dlc', 'all_dlcs', 'dlc_count', 'dlcs', 'has_bonus', 'bonus_count', 'bonuses'),
    }
    for fields in groups.values():
        for key in fields:
            if key in hint and key not in document:row[key] = hint[key]
    # Empty optional fields mean absent; explicit False and 0 still override local facts.
    for key in ('content_kind', 'content_role', 'requires_base_game', 'includes_base_game', 'identity_class'):
        value = document.get(key)
        if (value is None or value == '' or value == [] or value == {}) and key in hint:row[key] = hint[key]
    language_facts = language_projection(document)
    if language_facts:
        row.update(language_facts)
        return apply_payload_platforms(row, document)
    if not document.get('languages'):
        for key in ('languages', 'language_count', 'multi_language'):
            if key in hint:row[key] = hint[key]
        if hint.get('multi_language') and not hint.get('languages'):row['languages'] = []
    # The unit API may list only two named locales while the catalogue advertises MULTI12.
    # Preserve that distinct catalogue claim instead of replacing the authoritative list.
    if document.get('languages') and document.get('language_count') is None:
        try:announced = max(0,min(256,int(hint.get('language_count') or 0)))
        except (TypeError,ValueError,OverflowError):announced = 0
        if announced > len(row.get('languages') or []):row['catalog_language_count'] = announced
    return apply_payload_platforms(row, document)
