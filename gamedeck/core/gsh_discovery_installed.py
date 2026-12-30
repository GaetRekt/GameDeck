"""Mark Discovery cards whose game is installed (badge only).

Discovery records are remote presentation data and always say ``installed: False``.
A card is marked only by an exact Steam store id shared with the catalogue entry of a
game present in the library; uncertain identities on either side are left alone. The
sheet keeps resolving its trusted local entry before any action.
"""
from .installation_presence import files_gone


def _store_id(value):
    return value if type(value) is int and 0 < value < 0x80000000 else 0


def installed_store_ids(library, catalog):
    rows = [g for g in (library.list() or []) if isinstance(g, dict) and g.get('id') and g.get('catalog_id')]
    if not rows:
        return {}
    entries = catalog.get_many([g['catalog_id'] for g in rows]) or {}
    found = {}
    for game in rows:
        entry = entries.get(game['catalog_id']) or {}
        appid = _store_id(entry.get('store_appid'))
        if appid and not entry.get('identity_unreliable'):
            found.setdefault(appid, str(game['id']))
    return found


def mark_installed(value, ids, depth=0, gone=frozenset()):
    """Walk a Discovery response (shelves, lists, single cards), bounded in depth."""
    if not ids or depth > 6:
        return value
    if isinstance(value, list):
        for item in value:
            mark_installed(item, ids, depth + 1, gone)
    elif isinstance(value, dict):
        if 'store_appid' in value and 'title' in value:
            game = ids.get(_store_id(value.get('store_appid')))
            if game and value.get('installed') is False and not value.get('identity_unreliable'):
                value['installed'] = True
                value['installed_game_id'] = game
                if game in gone:
                    value['files_gone'] = True   # in the library, its files are not there any more
        else:
            for item in value.values():
                if isinstance(item, (dict, list)):
                    mark_installed(item, ids, depth + 1, gone)
    return value


def query_discovery_live(query, app, kind='capabilities', options=None):
    result = query(app, kind, options)
    try:
        from .discovery_local_matches import complete
        result = complete(app, str(kind or '').lower(), options, result)   # The game of that very name the online search lacks
    except Exception:  # an addition: the online answer stands without it
        pass
    try:
        if isinstance(result, dict) and result.get('ok') and str(kind or '').lower() != 'capabilities':
            mark_installed(result, installed_store_ids(app.library, app.catalog), gone={str(g.get('id')) for g in app.library.list() or [] if files_gone(g)})
    except Exception:  # the badge never costs a Discovery page
        pass
    try:
        if isinstance(result, dict) and result.get('ok') and str(kind or '').lower() in ('home', 'games', 'collection'):
            from .catalog_card_size import _cards, mark_sizes; mark_sizes(app.catalog, result)   # What the tile says under its cover
            from .steam_storage_estimate import mark_estimates; mark_estimates(app, result, _cards(result, []))   # else Steam's « Storage », « ≈ 12 Go »
    except Exception:  # nor the size
        pass
    try:
        if isinstance(result, dict) and result.get('ok') and str(kind or '').lower() != 'capabilities':
            from .catalog_card_size import _cards
            from .title_year import none_to_install; none_to_install(app.catalog, _cards(result, []))   # « Fable », 2027: its versions are an older game's
    except Exception:  # nor what it can install
        pass
    try:
        if isinstance(result, dict) and result.get('ok') and str(kind or '').lower() != 'capabilities':
            from .catalog_card_size import _cards
            from .origin_platform import learn_forms; learn_forms(app.catalog, _cards(result, []))   # « Portage PC » from the first page
    except Exception:  # nor what it knows of their form
        pass
    try:
        if isinstance(result, dict) and result.get('ok') and str(kind or '').lower() != 'capabilities':
            mark_platform(result)
            from .search_platforms import mark_borrowed; mark_borrowed(app, result)   # an update's or a soundtrack's edition: its game's number
            from .identity_platforms import ask_later; ask_later(app)   # The identities it wished to know
    except Exception:  # nor the platform
        pass
    return result


def mark_platform(value, depth=0):
    """Each card says its platform (origin_platform: a console game packed to run here is on its console)."""
    from .origin_platform import origin_platform
    if depth > 6:
        return value
    if isinstance(value, list):
        for item in value:
            mark_platform(item, depth + 1)
    elif isinstance(value, dict):
        if 'title' in value and ('store_appid' in value or 'platforms' in value):
            from .identity_platforms import identity_key, is_add_on_kind, kind_key, kind_of, pending, revision, want
            rev = revision()   # Before what is known is read — what arrives after is told
            value['platform'], value['platform_kind'] = origin_platform(value)
            value['identity'] = identity_key(value)   # The merged store keeps one tile per identity
            key = kind_key(value)
            kind = kind_of(key)
            if is_add_on_kind(kind):
                value['add_on'] = True   # An add-on by IGDB's type of the game, never a word of its title
            elif key and kind is None:
                want(key)
            if pending(value) or (key and kind is None):
                value['platform_pending'] = True   # The merged store asks again once its consoles are known
                value['platform_revision'] = rev   # Told when the background pass learns something since
        else:
            for item in value.values():
                if isinstance(item, (dict, list)):
                    mark_platform(item, depth + 1)
    return value
