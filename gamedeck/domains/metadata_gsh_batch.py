"""Prioritize already-published GameSourceHub 206/207 metadata over IGDB calls.

Batch only entries selected by a user (or explicit bounded enrichment job).
Never import/download games and never overwrite canonical title/Steam identity.
"""
from __future__ import annotations

from ..core.gsh_metadata_batch import alias_for_entry, verified_metadata
from ..core.gsh_discovery import query_discovery


def gsh_metadata_patches(app, entries):
    """At most one HTTPS discovery request for 100 selected *known* entries."""
    by_alias, collisions = {}, set()
    for entry in list(entries or [])[:100]:
        ident = alias_for_entry(entry)
        if not ident:
            continue
        if ident in by_alias:
            collisions.add(ident)
        else:
            by_alias[ident] = entry
    for ident in collisions:
        by_alias.pop(ident, None)
    if not by_alias:
        return {}
    try:
        reply = query_discovery(app, 'metadata', {'ids': list(by_alias)})
    except Exception:
        return {}
    if not isinstance(reply, dict) or not reply.get('ok'):
        return {}
    result = {}
    for row in reply.get('items', [])[:100]:
        if not isinstance(row, dict):
            continue
        entry = by_alias.get(row.get('requested_id'))
        patch = verified_metadata(entry, row) if entry else None
        if not patch:
            continue
        existing = entry.get('enrichment') if isinstance(entry.get('enrichment'), dict) else {}
        display = entry.get('metadata') if isinstance(entry.get('metadata'), dict) else {}
        # Source/user/official Steam metadata always wins over GSH fallback.
        facts = {k: v for k, v in patch['metadata'].items()
                 if not (entry.get(k) or existing.get(k) or display.get(k))}
        current_art = entry.get('artwork') if isinstance(entry.get('artwork'), dict) else {}
        artwork = {k: v for k, v in patch['artwork'].items() if not current_art.get(k)}
        if facts:
            facts['metadata_source_fallback'] = 'gamesourcehub'
        if facts or artwork:
            result[str(entry['id'])] = {'metadata': facts, 'artwork': artwork,**({'artwork_meta':patch['artwork_meta']} if patch.get('artwork_meta') else {})}
    return result
