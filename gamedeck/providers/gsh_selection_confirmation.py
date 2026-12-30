"""Refresh an expired explicit choice once, preserving generation and origin guards."""
import re
from ..core.gsh_execution_context import valid_selection_context
from .gsh_release_context import contextual_source
from ..core.source_identity import known_identity, published_id


async def confirmed_source(owner, entry, source, provider, source_id, options):
    selected, error = contextual_source(source, options)
    if not error:return selected, None
    context = options.get('release_context') if isinstance(options, dict) else None
    current = source.get('_gsh_list_context')
    current = current if isinstance(current,dict) else {}
    # A real published-source conflict is authoritative. Only missing persisted
    # proof after cache expiry may be re-read; never invent it from the frontend.
    if (not provider or not source_id or not isinstance(context, dict)
            or not valid_selection_context(context) or 'source_id' not in context
            or context.get('canonical_game_id') != source.get('canonical_game_id')
            or re.fullmatch(r'[a-f0-9]{24}',str(context.get('catalog_revision') or '')) is None
            or not published_id(context.get('source_id')) or current.get('source_id')
            or not known_identity(options.get('release_identity'))
            or not callable(getattr(owner, 'catalog_release_choices', None))):return None, error
    choices = await owner.catalog_release_choices(entry['id'])
    if not isinstance(choices, dict):return None, error
    if choices.get('ok') is False:return None, choices
    candidate = next((row for row in (choices.get('items') or []) if isinstance(row,dict)
                      and row.get('provider') == provider and row.get('id') == source_id), None)
    if not candidate or not owner._release_matches_entry(entry, candidate):return None, error
    return contextual_source(candidate, options)
