"""A search in the online catalogue also gives the game of that very name the local catalogue has.

« resident evil 4 » gave the remake and a fan project: the online catalogue's own search no longer lists the 2005 game,
which its releases still name — the local catalogue has thirty of them. The first page of such a search is completed with
the games of the local catalogue whose title is the words asked, or starts with them, that Steam names by a number and
that the answer does not hold. Nothing is taken out and nothing is asked on the network.
"""
from .package_pictures import package_pictures
from .steam_live_number import plain

MOST = 4


def _wanted(options):
    options = options if isinstance(options, dict) else {}
    text = plain(options.get('search'))
    try:
        first = int(options.get('page') or 0) == 0
    except (TypeError, ValueError):
        first = False
    filtered = any(str(options.get(name) or 'all').strip().lower() not in ('', 'all') for name in ('genre', 'source', 'platform'))
    return text if len(text) >= 2 and first and not filtered and not options.get('similar') else ''


def _number(value):
    try:
        number = int(value or 0)
    except (TypeError, ValueError):
        return 0
    return number if 0 < number < 0x80000000 else 0


def complete(app, kind, options, result):
    """``result`` of a search of games, with the local games it lacks. The exact title comes first."""
    if kind != 'games' or not isinstance(result, dict) or not result.get('ok') or not isinstance(result.get('items'), list):
        return result
    text = _wanted(options)
    if not text:
        return result
    from .gsh_discovery import _game
    held = {_number(item.get('store_appid')) for item in result['items']}
    first, last = [], []
    for row in app.search_catalog(text, 12) or []:
        number, title = _number(row.get('store_appid')), plain(row.get('title'))
        if not number or number in held or row.get('identity_unreliable') or row.get('stale') or row.get('platform_kind') or row.get('platform', 'pc') != 'pc':
            continue
        if title != text and not title.startswith(text + ' '):
            continue
        entry = app.catalog.get(row['id']) or row
        identity = str(row.get('identity') or '')
        item = _game({**entry, 'canonical_game_id': identity if identity.startswith('pc:') else row['id'], 'source_count': len(entry.get('sources') or [])})
        if item is None:
            continue
        if row.get('adult') is True:
            item['adult'] = True
        own = package_pictures(entry)
        if own:
            item['package_artwork'] = own
        held.add(number)
        (first if title == text else last).append(item)
        if len(first) + len(last) >= MOST:
            break
    if not first and not last:
        return result
    # More pages to come: the count of the pages stays the online catalogue's.
    counted = {} if result.get('has_more') or not isinstance(result.get('total'), int) else {'total': result['total'] + len(first) + len(last)}
    return {**result, 'items': first + result['items'] + last, 'local_matches': len(first) + len(last), **counted}


__all__ = ['complete']
