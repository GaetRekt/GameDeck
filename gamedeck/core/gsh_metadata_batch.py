"""Read-only GSH 0.1.206+ canonical metadata adapter for GameDeck.

Discovery is advisory display metadata, never an installation source or an
identity authority. The endpoint is a bounded, local GSH SQLite lookup.
"""
from __future__ import annotations

import re
from .i18n import tr

_MAX_BATCH = 100
_ID = re.compile(r'^[a-zA-Z0-9][a-zA-Z0-9:_./-]{0,179}$')
_META_FIELDS = ('description', 'genres', 'themes', 'game_modes', 'platforms',
                'developers', 'publishers', 'franchises', 'collections',
                'player_perspectives', 'screenshots', 'release_date', 'rating',
                'coop', 'multiplayer')


def clean_ids(values):
    """No arbitrary strings, commas or query injection in Discovery metadata URLs."""
    if isinstance(values, str):
        values = values.split(',')
    if not isinstance(values, (tuple, list)):
        return []
    out = []
    for raw in values[:_MAX_BATCH + 1]:
        if not isinstance(raw, str):
            continue
        value = raw.strip()
        if _ID.fullmatch(value) and '://' not in value and '..' not in value and value not in out:
            out.append(value)
        if len(out) >= _MAX_BATCH:
            break
    # Backend also accepts canonical IDs, but never sends unbounded query strings.
    while out and len(','.join(out)) > 7800:
        out.pop()
    return out


def alias_for_entry(entry):
    """Prefer explicitly bound IDs, not guesses based on noisy release names."""
    if not isinstance(entry, dict):
        return ''
    if entry.get('identity_ambiguous') is True:
        return ''
    for key in ('canonical_game_id', 'catalog_identity'):
        value = entry.get(key)
        if isinstance(value, str) and value.startswith('pc:') and _ID.fullmatch(value):
            return value
    # A card of GameSourceHub's shelves IS an identity — its id is « pc:igdb:1077 » (Super
    # Mario Galaxy), with no canonical_game_id: its consoles were never asked and the Top 50 said « pc »
    card = entry.get('id')
    if isinstance(card, str) and re.fullmatch(r'pc:(?:igdb|steam):[1-9]\d{0,9}', card):
        return card
    ids = entry.get('external_ids') if isinstance(entry.get('external_ids'), dict) else {}
    for source in (entry.get('store_appid'), entry.get('steam_appid'), ids.get('steam_appid')):
        try:
            number = int(source)
        except (ValueError, TypeError, OverflowError):
            continue
        if 0 < number < 0x80000000:
            return f'pc:steam:{number}'
    enrichment = entry.get('enrichment') if isinstance(entry.get('enrichment'), dict) else {}
    for source in (entry.get('igdb_id'), ids.get('igdb_id'), enrichment.get('igdb_id')):
        try:
            number = int(source)
        except (ValueError, TypeError, OverflowError):
            continue
        if number > 0:
            return f'pc:igdb:{number}'
    # In compact GameSourceHub index imports the canonical ID can be present
    # on each release only. All releases must agree before using that identity.
    sources = entry.get('sources') if isinstance(entry.get('sources'), list) else []
    canonical = {row.get('canonical_game_id') for row in sources[:64]
                 if isinstance(row, dict) and isinstance(row.get('canonical_game_id'), str)
                 and row['canonical_game_id'].startswith('pc:')
                 and _ID.fullmatch(row['canonical_game_id'])}
    return next(iter(canonical)) if len(canonical) == 1 else ''


def normalize_batch(doc, requested, origin, normalize_game):
    """Normalize GSH public metadata and refuse unproven item/alias bindings."""
    wanted = set(clean_ids(requested))
    if not isinstance(doc, dict):
        return {'ok': False, 'error': tr('Fiches du catalogue en ligne illisibles', 'The online catalog’s pages cannot be read')}
    if doc.get('ok') is False:
        return {'ok': False, 'error': tr('Fiches du catalogue en ligne indisponibles', 'The online catalog’s pages are unavailable')}
    data = doc.get('data') if isinstance(doc.get('data'), dict) else doc
    rows = data.get('items')
    if not isinstance(rows, list):
        return {'ok': False, 'error': tr('Liste de métadonnées manquante', 'Metadata list missing')}
    out, seen = [], set()
    for row in rows[:_MAX_BATCH]:
        if not isinstance(row, dict):
            continue
        raw = row.get('game') if isinstance(row.get('game'), dict) else row
        if not any(raw.get(k) for k in ('title', 'name', 'canonical_title', 'display_title')):
            nested = raw.get('metadata') if isinstance(raw.get('metadata'), dict) else {}
            if nested.get('name') or nested.get('title'):
                raw = {**nested, **raw, 'title': nested.get('title') or nested.get('name')}
        # GameSourceHub names it ``requested_game_id`` (an alias such as pc:igdb:… resolved to
        # its canonical game); without it, an alias lookup was always reported missing.
        requested_id = str(row.get('requested_id') or row.get('requestedId') or row.get('requested_game_id') or row.get('lookup_id') or '')
        if not requested_id:
            for field in ('canonical_game_id', 'canonical_id', 'id'):
                value = raw.get(field)
                if isinstance(value, str) and value in wanted:
                    requested_id = value
                    break
        if requested_id not in wanted or requested_id in seen:
            continue
        projected = normalize_game(raw, origin)
        if not projected:
            continue
        # An alias collision is never resolved here. The server omits ambiguous
        # aliases and we additionally enforce the exact requested ID.
        seen.add(requested_id)
        metadata = {key: projected[key] for key in _META_FIELDS if projected.get(key)}
        out.append({'requested_id': requested_id,
                    'canonical_game_id': str(raw.get('canonical_game_id') or raw.get('canonical_id') or '')[:180],
                    'presentation': projected,
                    'metadata': metadata,
                    'artwork': {k: v for k, v in projected.get('artwork', {}).items() if v},
                    'store_appid': projected.get('store_appid') or 0})
    return {'ok': True, 'schema': str(data.get('schema') or '')[:80],
            'metadataSource': str(data.get('metadataSource') or '')[:60],
            'requested': len(wanted), 'items': out,
            'missing': [x for x in clean_ids(requested) if x not in seen]}


def verified_metadata(entry, result):
    """Accept only a matching provider alias and compatible known Steam/title IDs."""
    from .catalog_match import _title_compatible

    if not isinstance(entry, dict) or not isinstance(result, dict):
        return None
    requested = alias_for_entry(entry)
    if not requested or result.get('requested_id') != requested:
        return None
    remote = result.get('presentation') or {}
    if not _title_compatible(str(entry.get('title') or ''), str(remote.get('title') or '')):
        return None
    try:
        local_appid = int(entry.get('store_appid') or 0)
        remote_appid = int(result.get('store_appid') or 0)
    except (ValueError, TypeError, OverflowError):
        return None
    if local_appid and remote_appid and local_appid != remote_appid:
        return None
    facts = result.get('metadata') if isinstance(result.get('metadata'), dict) else {}
    # Never import a remote name, ID, Steam binding or match score as a mutation.
    metadata = {k: v for k, v in facts.items() if k in _META_FIELDS and v}
    artwork = result.get('artwork') if isinstance(result.get('artwork'), dict) else {}
    artwork = {k: v for k, v in artwork.items()
               if k in {'cover', 'hero', 'header', 'logo', 'icon'} and
               isinstance(v, str) and v.startswith('https://')}
    from .artwork_roles import metadata_for_urls
    art_meta=metadata_for_urls(artwork,[remote])
    return {'metadata': metadata, 'artwork': artwork,**({'artwork_meta':art_meta} if art_meta else {})} if metadata or artwork else None
