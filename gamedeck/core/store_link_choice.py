"""« Choisir le jeu sur Steam… »: the player names the game, sees what Steam's store has, and links the one meant.

Two questions, neither of which writes anything: which Steam games answer a name (eight at most, with their picture),
and what linking one of them would do. Linking a number another entry of the catalogue already has joins the two entries
(`catalog_metadata_coalesce`): the player is told the other entry's name before, never after.
"""
from .redaction import redact_text
from .store_metadata_shared import StoreRateLimited

MOST = 8
MAX_QUERY = 120


def _number(value):
    try:return max(0, int(value or 0))
    except (TypeError, ValueError, OverflowError):return 0


def default_query(service, entry):
    """What is typed for the player at first: the game's title without what a source adds to it."""
    queries = service._search_queries(entry)
    return queries[0] if queries else str(entry.get('title') or '').strip()


def candidates(service, entry, query=''):
    """Steam's games for ``query`` (the entry's own title when empty), the closest to what was asked first."""
    asked = ' '.join(str(query or '').split())[:MAX_QUERY]
    typed = bool(asked)
    asked = asked or default_query(service, entry)
    if not asked:return {'ok': True, 'query': '', 'items': []}
    try:
        rows = service._search(asked)
        # Steam finds nothing for « Ninja Gaiden Sigma », which it writes « Σ »: the same words without the last ones
        words = asked.split()
        while not rows and not typed and len(words) > 1 and len(asked.split()) - len(words) < 2:
            words.pop()
            rows = service._search(' '.join(words))
    except StoreRateLimited as ex:return {'ok': False, 'rate_limited': True, 'retry_after': ex.retry_after, 'query': asked, 'items': []}
    except Exception as ex:return {'ok': False, 'query': asked, 'error': redact_text(ex), 'items': []}
    titles = [asked] if typed else (service._queries(entry) or [asked])
    items, seen = [], set()
    for row in rows or []:
        app = _number(row.get('id'))
        if not app or app in seen:continue
        seen.add(app)
        items.append({'app_id': app, 'name': str(row.get('name') or ''), 'image': str(row.get('tiny_image') or ''),
                      'score': max(service._score(title, row.get('name') or '') for title in titles)})
    items.sort(key=lambda row: -row['score'])   # stable: at the same score, Steam's own order
    return {'ok': True, 'query': asked, 'current': _number(entry.get('store_appid')), 'items': items[:MOST]}


def preview(catalog, catalog_id, app_id):
    """What linking ``app_id`` to the entry does: ``joins`` = the other entry it would become one game with.
    ``apart``: both are installed — the catalogue then keeps the two."""
    entry = catalog.get(catalog_id)
    if not entry:return {'ok': False, 'error': 'Catalog entry not found'}
    app = _number(app_id)
    other = catalog.by_store_appid(app) if app else None
    if not other or str(other.get('id') or '') == str(entry.get('id') or ''):return {'ok': True, 'joins': None}
    versions = len(other.get('sources') or []) or _number(other.get('source_count'))
    both = len({str(game['installed_game_id']) for game in (entry, other) if game.get('installed') and game.get('installed_game_id')}) > 1   # the joining's own rule
    return {'ok': True, 'joins': {'id': str(other.get('id') or ''), 'title': str(other.get('title') or ''), 'installed': bool(other.get('installed')),
                                  'versions': versions, 'apart': both}}
