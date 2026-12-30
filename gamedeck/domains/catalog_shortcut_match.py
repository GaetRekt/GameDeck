"""Matching a Steam shortcut GameDeck does not manage against the catalogue, without waking the whole catalogue twice.

The page of any non-Steam shortcut — another launcher's game, a game added by hand — asks whether the catalogue
knows that game, to offer « Gérer avec GameDeck ». The answer comes from the fully parsed catalogue, which is
released after 90 s without use: opening such a page then parsed catalog.json again (156 MB)
and built a comparison index over every title — each time the page was opened.

An answer already given for this title and this very catalogue file is given again: the comparison itself is not
redone. Only the matched game's identifier is kept, its row is read back from the catalogue's index, so the
memory does not hold the catalogue. A changed catalogue file empties the memory.

an earlier version. The first comparison for a title no longer parses the catalogue either: without a Store AppID it reads the
titles the index holds (`catalog_title_index`). And it is an adoption — « this shortcut is that game » — so the
comparison is the strict one: « Battle.net » was offered as « Mega Man Battle Network Legacy Collection » (0.94), a title holding the other anywhere, even inside a word, being enough.
"""
from ..core.catalog_title_index import compared_form, match_title
from ..core.steam_native import match_catalog

MEMO_MAX = 512
_memo = {'identity': None, 'answers': {}}


def _answers(catalog):
    identity = getattr(catalog, '_file_identity', lambda: None)()
    if identity is None:
        return None
    if _memo['identity'] != identity:
        _memo['identity'], _memo['answers'] = identity, {}
    return _memo['answers']


def _of_store(catalog, appid):
    """The game shown for a Store AppID from the index, {} when no game has it; None when only the whole catalogue
    can tell — two games share it, or there is no index."""
    try:
        if not catalog._index_fresh():return None
        with catalog._index_connect() as con:
            if not con.execute("select 1 from meta where key='ties'").fetchone():return None
            if con.execute("select 1 from ties where kind='store' and key=?", (appid,)).fetchone():return None
        row = catalog.by_store_appid(appid)
        return row if row and not row.get('stale') else {}
    except Exception:
        return None


def shortcut_match(catalog, title, store_appid, limit=5):
    """What ``match_catalog`` answers over the live catalogue with its strict comparison."""
    try:
        appid = int(store_appid or 0)
    except (TypeError, ValueError):
        appid = 0
    key, answers = (compared_form(title), appid, int(limit or 5)), _answers(catalog)
    known = answers.get(key) if answers is not None else None
    if known is not None:
        if not known['game']:
            return {**known['answer'], 'game': None}
        row = catalog.index_get(known['game'])
        if isinstance(row, dict):
            return {**known['answer'], 'game': row}
    held = _of_store(catalog, appid) if appid else None
    if held is not None:  # the one game of that Store AppID, or none: then its title decides
        result = {'matched': True, 'score': 1.0, 'method': 'store_appid', 'game': held, 'suggestions': [held]} if held else match_title(catalog, title, limit, strict=True)
    elif appid:  # shared by several games: the order of the whole catalogue decides between them
        rows, index = catalog.live_rows_and_index()
        result = match_catalog(rows, title, appid, limit, index=index, strict=True)
    else:
        result = match_title(catalog, title, limit, strict=True)
    game = result.get('game') if isinstance(result.get('game'), dict) else None
    # A Store AppID answer lists whole rows as suggestions: only the compact title answers are remembered.
    if answers is not None and result.get('method') != 'store_appid' and (game is None or game.get('id')):
        if len(answers) >= MEMO_MAX:
            answers.pop(next(iter(answers)))
        answers[key] = {'game': str(game['id']) if game else '', 'answer': {k: v for k, v in result.items() if k != 'game'}}
    return result
