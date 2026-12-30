"""Read-only, bounded GameDeck alternative catalogue browser.

Uses the existing on-disk SQLite catalogue index, never re-fetches GameSourceHub,
never hydrates all rows, and returns at most PAGE_MAX minimal cards per request.

Searches and filters used to ``json.loads`` every catalogue row on every
keystroke (~0.3 s for 20 000 games on a desktop CPU, linear in the catalogue). A small
side table ``<catalog>.browse.sqlite`` now holds, per row, only what the filters read
(case-folded title, installed/stale flags, providers, case-folded genres, and 
whether the game is a PC one). It is written with the index, or built on the first page
asked after an update changed its schema, and a page is then two indexed SQLite reads. Same matching rules as before; if the side table cannot be built the
bounded cursor scan below is still used.
"""
from __future__ import annotations

import json
import time
import os
import re
import threading
import unicodedata
from .i18n import tr
try:
    import sqlite3
    SQLITE_ERROR = sqlite3.Error
except ImportError:  # Some Decky embedded Python builds omit sqlite3.
    sqlite3 = None
    SQLITE_ERROR = OSError
from contextlib import closing
from typing import Any

from . import genre_names
from .adult_content import adult_content
from .console_editions import RULE_REVISION, console_only

PAGE_MAX = 48
QUERY_MAX = 100
BROWSE_SCHEMA = f'gamedeck-browse-v9-console{RULE_REVISION}'   # v2: the genres are those `genre_names` keeps, under one name each;
# v3: a `pc` column, 0 for a console edition the Store leaves to ROMDeck (`console_editions`)
# v4: the names several releases give a game under another title (« Metro Redux Bundle » is « Metro 2033 Redux »), searched too
# v5: its year (the sort), its Steam number and its size (catalog_card_size): the online cards take their size from it
# v6: without a Steam number, its IGDB one below zero, for the same use
# v7: a later name of the same series one release gives (« Counter-Strike 2 » for « Counter-Strike: Global Offensive »)
# v8: no year nor number of a game to come its releases cannot be (title_year)
# v9: the day it came out (`released`, in the place of its year alone) and its name as it is sorted (`title_key`)
# « Trier » of « Tous les jeux »: the latest released first (a day to come is no newest game: « 2040 »), or by name. Without one, the
# installed games, then the order of the index (the words asked first in a search)
SORTS = {'title': ' ORDER BY title_key, ord', 'released': " ORDER BY CASE WHEN released > CAST(strftime('%Y%m%d', 'now') AS INTEGER) THEN 0 ELSE released END DESC, ord"}
_SEP = '\x1f'
_BUILD_LOCK = threading.Lock()


def _integer(value: Any, default: int, minimum: int, maximum: int) -> int:
    try:
        return min(max(int(value), minimum), maximum)
    except (TypeError, ValueError, OverflowError):
        return default


from .origin_platform import origin_platform
from .identity_platforms import identity_key, kind_key, kind_of, want
from .package_pictures import package_pictures
from .game_day import game_day
from .game_year import game_year, mixed_years
from .search_platforms import add_on, identity_title
from .steam_live_names import without_year
from .card_cover import card_cover
from .catalog_card_size import card_size, game_number, size_columns
from .title_year import as_known
from .installation_presence import files_gone


def _card(row: dict) -> dict:
    row = as_known(row)
    art = row.get('artwork') if isinstance(row.get('artwork'), dict) else {}
    own = package_pictures(row)   # a package of games: what its own releases show
    doubt = mixed_years(row)   # two games of one name in the entry: no year at all
    year = 0 if doubt else game_year(row)
    title, named = str(row.get('title') or ''), identity_title(row)
    sources = row.get('sources') if isinstance(row.get('sources'), list) else []
    providers = []
    for source in sources:
        if not isinstance(source, dict):
            continue
        name = str(source.get('provider') or '')
        if name and name not in providers:
            providers.append(name)
        if len(providers) >= 3:
            break
    return {
        'id': str(row.get('id') or ''),
        'title': without_year(title) if doubt else title,
        **({'display_title': without_year(named) if doubt else named} if named else {}),   # as a search of the merged store says it
        'artwork': {**{key: str(art.get(key) or '') for key in ('header', 'hero')}, 'cover': card_cover(row)},
        'installed': bool(row.get('installed')),
        'installed_game_id': str(row.get('installed_game_id') or ''),
        'stale': bool(row.get('stale')),
        'update_available': bool(row.get('update_available')),
        'identity_unreliable': bool(row.get('identity_unreliable')),
        'source_count': len(sources),
        'providers': providers,
        'genres': _genres(row)[:4],
        'store_appid': _integer(row.get('store_appid'), 0, 0, 2**32 - 1),
        **dict(zip(('platform', 'platform_kind'), origin_platform(row))),   # A console game packed to run here is on its console
        'identity': identity_key(row),   # The merged store keeps one tile per identity
        **({'year': year} if year else {}),
        **({'size': size} if (size := card_size(sources)) else {}),   # What the tile says under its cover
        **({'package_artwork': own} if own else {}),
        **({'add_on': True} if add_on(row) else {}),   # « Hitman 3: The Disruptor Pack »: no game
        **({'adult': True} if adult_content(row) else {}),   # Left out of Découvrir by default
        **({'other_game': True} if row.get('other_game') else {}),   # The merged store leaves it out
    }


def overlay_live_install(page: dict, library_rows: Any) -> dict:
    """Correct the install flag of the returned cards from the live library.

    catalog.json (hence the SQLite index) is committed in the background after an
    install/uninstall, minutes later on a large catalogue. Conservative on purpose:
    a card loses ``installed`` only when its library game no longer exists, and gains
    it only from an exact ``catalog_id`` link (adopted/Steam-linked rows keep the index).
    """
    items = page.get('items') if isinstance(page, dict) else None
    if not page.get('ok') or not isinstance(items, list) or not isinstance(library_rows, list):
        return page
    game_ids, by_catalog, gone = set(), {}, {str(row.get('id')) for row in library_rows if files_gone(row)}
    for row in library_rows:
        if isinstance(row, dict) and row.get('id'):
            game_ids.add(str(row['id']))
            if row.get('catalog_id'):
                by_catalog.setdefault(str(row['catalog_id']), str(row['id']))
    for card in items:
        if not isinstance(card, dict):
            continue
        if card.get('installed'):
            gid = str(card.get('installed_game_id') or '')
            if gid and gid not in game_ids:
                card['installed'] = False; card['installed_game_id'] = ''; card['update_available'] = False
        elif str(card.get('id') or '') in by_catalog:
            card['installed'] = True; card['installed_game_id'] = by_catalog[str(card['id'])]
        if card.get('installed') and str(card.get('installed_game_id') or '') in gone: card['files_gone'] = True
    return page


def _genres(row: dict) -> list[str]:
    enrich = row.get('enrichment') if isinstance(row.get('enrichment'), dict) else {}
    meta = row.get('metadata') if isinstance(row.get('metadata'), dict) else {}
    genres = row.get('genres') or row.get('genre') or enrich.get('genres') or enrich.get('genre') or meta.get('genres') or []
    return genre_names.genres(genres, 8)


def _other_names(row: dict) -> list:
    """The names several releases of a game give, that its title does not hold (« Metro Redux Bundle »: « metro 2033 redux »),
    then a name one release gives that goes on from the head of its title: the game under its later name (« Counter-Strike:
    Global Offensive » is « counter-strike 2 » today). Another game a lone release names is no name of this one."""
    said, own = {}, str(row.get('title') or '').casefold()
    head = own.split(':')[0].strip()
    for source in row.get('sources') if isinstance(row.get('sources'), list) else []:
        name = (source.get('identity_title') or source.get('title')) if isinstance(source, dict) else None
        if isinstance(name, str) and name:
            said[name.casefold()] = said.get(name.casefold(), 0) + 1
    several = [name for name, times in said.items() if times > 1 and name not in own]
    later = [name for name, times in said.items() if times == 1 and name not in own and len(head) >= 4 and name.startswith(head + ' ')]
    return (several + later)[:8]


def _is_match(row: dict, needle: str, state: str, include_stale: bool, provider: str = "all", category: str = "all") -> bool:
    if not include_stale and row.get('stale'):
        return False
    if console_only(row):
        return False
    if state == 'installed' and not row.get('installed'):
        return False
    if state == 'available' and row.get('installed'):
        return False
    sources = row.get('sources') if isinstance(row.get('sources'), list) else []
    if provider != 'all' and not any(isinstance(src, dict) and src.get('provider') == provider
                                    for src in sources):
        return False
    if category != 'all' and not any(category.casefold() in genre.casefold() for genre in _genres(row)):
        return False
    title = str(row.get('title') or '').casefold()
    return not needle or any(needle in name or _all_words(needle, name) for name in (title, *_other_names(row)))


_APOSTROPHES = "'’"


def _words(text: str) -> list:
    """The words of what is searched: « call of duty black ops » finds « Call of Duty: Black Ops », « baldurs gate »
    « Baldur's Gate ». Read as one string, the colon and the apostrophe left both without a game."""
    return re.findall(r'[^\W_]+', text.translate({ord(c): None for c in _APOSTROPHES}))[:12]


def _all_words(needle: str, title: str) -> bool:
    """Each word asked starts a word of the title (« 01 » is not in « 001 »)."""
    title, words = title.translate({ord(c): None for c in _APOSTROPHES}), _words(needle)
    return bool(words) and all(re.search(r'(?<![^\W_])' + re.escape(word), title) for word in words)


# ---- filter side table ---------------------------------------------------------------

def _browse_path(catalog: Any):
    return catalog._index_path().with_name(catalog.store.path.name + '.browse.sqlite')


def _browse_key(path) -> str | None:
    if sqlite3 is None or not path.is_file():
        return None
    try:
        with closing(sqlite3.connect(path.absolute().as_uri() + '?mode=ro', uri=True, timeout=2)) as con:
            meta = dict(con.execute('select key, value from meta').fetchall())
    except SQLITE_ERROR:
        return None
    return meta.get('file_key') if meta.get('schema') == BROWSE_SCHEMA else None


def _storable(text: str) -> str:
    """A text as the table keeps it. SQLite takes no lone surrogate: one title cut in the middle of an emoji kept the
    whole table from being written, and every filtered page read every game. Kept as its escape, on both sides."""
    return text.encode('utf-8', 'backslashreplace').decode('utf-8')


_LETTERS = str.maketrans({'æ': 'ae', 'œ': 'oe', 'ø': 'o', 'ł': 'l', 'đ': 'd'})


def title_key(name: str) -> str:
    """A name as « Trier par nom » compares it: neither its accents nor the marks before its first letter (« 'n Verlore Verstand »
    is at N); one no letter from A to Z begins — a number, another alphabet — comes before A, with the others (« # »)."""
    bare = ''.join(c for c in unicodedata.normalize('NFKD', str(name or '').casefold()) if not unicodedata.combining(c)).translate(_LETTERS)
    bare = re.sub(r'^[\W_]+', '', bare)
    return bare if 'a' <= bare[:1] <= 'z' else '\x01' + bare


def letter_of(name: str) -> str:
    """The letter a name is under in « Aller à la lettre », « # » for none."""
    first = title_key(name)[0]
    return '#' if first == '\x01' else first.upper()


# What `_filter_row` gives after the game's place, in its order; the same row rewritten where a game changed (catalog_index_patch)
FILTERS = ('title_fold', 'installed', 'stale', 'providers', 'genres_fold', 'pc', 'names_fold', 'released', 'title_key', 'appid', 'size_min', 'size_max')
UPDATE_FILTERS = f"update browse set {', '.join(f'{name}=?' for name in FILTERS)} where ord=?"
INSERT_FILTERS = f"insert into browse values(?{',?' * len(FILTERS)})"


def _filter_row(ord_: int, item: dict) -> tuple:
    item = as_known(item)
    providers = []
    for src in (item.get('sources') if isinstance(item.get('sources'), list) else []):
        if isinstance(src, dict):
            name = src.get('provider')
            if isinstance(name, str) and name and name not in providers:
                providers.append(name)
    genres = [g.casefold() for g in _genres(item)]
    name, doubt = identity_title(item) or str(item.get('title') or ''), mixed_years(item)   # as the card says it
    return (ord_, _storable(str(item.get('title') or '').casefold()), 1 if item.get('installed') else 0, 1 if item.get('stale') else 0,
            _storable(_SEP + _SEP.join(providers) + _SEP) if providers else '', _storable(_SEP + _SEP.join(genres) + _SEP) if genres else '',
            0 if console_only(item) else 1, _storable(_SEP.join(_other_names(item))),
            0 if doubt else game_day(item), _storable(title_key(without_year(name) if doubt else name)), game_number(item), *size_columns(item.get('sources')))


def _write_browse(catalog: Any, key: str, games) -> bool:
    """Write the side table for index ``key`` from ``games`` — (ord, game) pairs; False when the index moved meanwhile."""
    path = _browse_path(catalog)
    tmp = path.with_name(f'{path.name}.{os.getpid()}.{threading.get_ident()}.tmp')
    try:
        tmp.unlink(missing_ok=True)
        with closing(sqlite3.connect(str(tmp))) as out:
            out.executescript('pragma journal_mode=off; pragma synchronous=off;'
                              'create table meta(key text primary key, value text);'
                              'create table browse(ord integer primary key, title_fold text, installed integer, stale integer,'
                              ' providers text, genres_fold text, pc integer, names_fold text, released integer, title_key text, appid integer, size_min integer, size_max integer);')
            batch = []
            for ord_, item in games:
                if not isinstance(item, dict) or not item.get('id'):
                    continue
                batch.append(_filter_row(int(ord_), item))
                if len(batch) >= 2000:
                    out.executemany(INSERT_FILTERS, batch); batch.clear()
            if batch:
                out.executemany(INSERT_FILTERS, batch)
            out.executemany('insert into meta values(?,?)', [('schema', BROWSE_SCHEMA), ('file_key', key)])
            out.commit()
        if catalog._index_fresh() != key:      # the catalogue was replaced while we read it
            tmp.unlink(missing_ok=True)
            return False
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
        from .atomic_io import take_folder_owner
        take_folder_owner(path)   # Owned as its folder, as atomic_io's files are
        try: path.with_name(path.name + '-journal').unlink(missing_ok=True)   # See catalog_sqlite._drop_left_journal
        except OSError: pass
        catalog._gd_browse_key = key
        return True
    except (OSError, ValueError, SQLITE_ERROR):
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        return False


def _build_browse(catalog: Any, key: str) -> bool:
    """The side table from the index itself, every game read in full: for an index that came without it."""
    def games():
        with catalog._index_connect() as src:
            for ord_, raw in src.execute('SELECT ord, json FROM games ORDER BY ord'):
                try:
                    yield ord_, json.loads(raw)
                except ValueError:
                    continue
    return _write_browse(catalog, key, games())


def build_browse_with_index(catalog: Any, key: str, rows: list) -> bool:
    """The side table written when the index is, from the games the index was just built from. The first
    filtered page after a change of the catalogue read every game in full to build it (2 s for 16 000 games on a
    console, and as much again for whatever else was reading them at that moment)."""
    if sqlite3 is None:
        return False
    with _BUILD_LOCK:
        return _write_browse(catalog, key, enumerate(rows))


def _browse_ready(catalog: Any, key: str, *, build: bool) -> bool:
    if sqlite3 is None:
        return False
    path = _browse_path(catalog)
    if getattr(catalog, '_gd_browse_key', None) == key:
        if path.is_file():
            return True
        catalog._gd_browse_key = None  # a cache purge removed the side table
    if _browse_key(path) == key:
        catalog._gd_browse_key = key
        return True
    # A table that could not be written (disk full, folder read-only) is not built again for a minute: each letter
    # typed in the search read the 16 000 games to build it, then again to answer without it.
    failed = getattr(catalog, '_gd_browse_failed', None)
    if not build or failed and failed[0] == key and time.monotonic() - failed[1] < 60:
        return False
    with _BUILD_LOCK:  # one build at a time; a concurrent request waits and reuses it
        if (getattr(catalog, '_gd_browse_key', None) == key and path.is_file()) or _browse_key(path) == key:
            catalog._gd_browse_key = key
            return True
        built = _build_browse(catalog, key)
        catalog._gd_browse_failed = None if built else (key, time.monotonic())
        return built


def _asked(needle: str, state: str, include_stale: bool, provider: str, category: str) -> tuple:
    """What the search and the filters keep, as the side table reads it: the clause and its values."""
    where, args = ['pc = 1'], []   # Never a console edition
    if needle:
        words = _words(needle)   # the words as they are written, or each of them wherever it is in the title
        ways = []
        for field in ('title_fold', 'names_fold'):   # its title, else a name several of its releases give
            bare = f"replace(replace({field}, '''', ''), '’', '')"
            ways.append(f'instr({field}, ?) > 0' + (' OR (' + ' AND '.join([f'instr({bare}, ?) > 0'] * len(words)) + f' AND all_words({field}))' if words else ''))
            args.extend([_storable(needle), *map(_storable, words)])
        where.append('(' + ' OR '.join(ways) + ')')
    if state == 'installed':
        where.append('installed = 1')
    elif state == 'available':
        where.append('installed = 0')
    if not include_stale:
        where.append('stale = 0')
    if provider != 'all':
        where.append('instr(providers, ?) > 0'); args.append(_storable(_SEP + provider + _SEP))
    if category != 'all':
        where.append('instr(genres_fold, ?) > 0'); args.append(_storable(category.casefold()))
    return ' WHERE ' + ' AND '.join(where), args


def _reader(catalog: Any, needle: str):
    """The side table, read only; `all_words` is asked for the few titles that hold every word."""
    con = sqlite3.connect(_browse_path(catalog).absolute().as_uri() + '?mode=ro', uri=True, timeout=2)
    con.create_function('all_words', 1, lambda names: any(_all_words(needle, name) for name in str(names or '').split(_SEP)))
    return con


def _filtered_page(catalog: Any, key: str, needle: str, state: str, include_stale: bool, provider: str,
                   category: str, start: int, size: int, sort: str = '') -> dict | None:
    clause, args = _asked(needle, state, include_stale, provider, category)
    with closing(_reader(catalog, needle)) as con:
        total = int(con.execute('SELECT COUNT(*) FROM browse' + clause, args).fetchone()[0])
        # The one page of every game — the installed games first, the parasite titles last
        # (« "Life" not found; »), as « Tous les jeux du Catalogue » did before it became this rubric
        last = _parasites(catalog, key, con)
        marks = ','.join(str(int(o)) for o in last)
        order = ' ORDER BY installed DESC, ' + (f'(ord IN ({marks})), ' if marks else '') + 'ord'
        if sort in SORTS:order = SORTS[sort]   # Asked by the player: the installed games are then where their name or their year puts them
        ranked = _ranked(catalog, key, con, clause, args, needle, last) if needle and sort not in SORTS and 1 < total <= RANKED_MOST else None
        if ranked is None and needle and sort not in SORTS:order = order.replace('installed DESC, ', 'installed DESC, instr(title_fold, ?) = 0, ', 1)   # the very words asked first
        ords = ranked[start:start + size] if ranked is not None else [int(r[0]) for r in con.execute('SELECT ord FROM browse' + clause + order + ' LIMIT ? OFFSET ?',
                                                (*args, *([_storable(needle)] if needle and sort not in SORTS else ()), size, start))]
    cards = []
    if ords:
        with catalog._index_connect() as conn:
            marks = ','.join('?' * len(ords))
            rows = dict(conn.execute(f'SELECT ord, json FROM games WHERE ord IN ({marks})', ords).fetchall())
        for o in ords:
            item = json.loads(rows[o]) if o in rows else None
            if isinstance(item, dict) and item.get('id'):
                cards.append(_card(item))
                kind = kind_key(item) if needle else ''
                if kind and kind_of(kind) is None:
                    want(kind)   # asked in the background, as a search of the merged store does
    if needle and sort not in SORTS:
        cards.sort(key=lambda card: bool(card.get('add_on')))   # the games found first, their add-ons after them
    if catalog._index_fresh() != key:
        return None   # catalogue swapped mid-request: let the caller answer "retry"
    return {'ok': True, 'index_ready': True, 'items': cards, 'total': total, 'offset': start, 'limit': size}


RANKED_MOST = 1000   # beyond (a letter or two typed), the games come by the letters alone


def _ranked(catalog: Any, key: str, con, clause: str, args: list, needle: str, last: tuple) -> list | None:
    """Every game a search found, in the order of the catalogue's other search (search_relevance.relevant): the known games holding
    the words first, wherever they stand in the name. By the letters alone « mario » opened on Bomber-Mario and Mario Builder, the great
    ones a page further. The installed games stay before the others, the parasite titles after. None: too many for it."""
    from .search_relevance import read_known, relevant
    asked = (key, needle, clause, tuple(args))
    kept = getattr(catalog, '_gd_browse_ranked', None)
    if isinstance(kept, tuple) and kept[0] == asked:
        return kept[1]
    # with the names its releases give (« counter-strike 2 » for Counter-Strike: Global Offensive): a game found by one of
    # them is ranked by it, not put after every title holding the words (Counter-Strike 2D before Counter-Strike 2)
    rows = [{'ord': int(o), 'title': title, 'installed': bool(here), 'score': 1.0,
             'sources': [{'search_titles': [n for n in str(names or '').split(_SEP) if n][:4]}]} for o, title, here, names in con.execute(
        'SELECT ord, title_fold, installed, names_fold FROM browse' + clause + ' ORDER BY ord', args)]
    known = read_known(catalog, [row['ord'] for row in rows], {})
    for row in rows:
        row['notoriety'] = known.get(row['ord'], -1)
    ranked = relevant(rows, needle)
    seen = {row['ord'] for row in ranked}
    ranked += [row for row in rows if row['ord'] not in seen]   # found by a name of its releases: still an answer
    ords = [row['ord'] for row in sorted(ranked, key=lambda row: (not row['installed'], row['ord'] in last))]
    catalog._gd_browse_ranked = (asked, ords)
    return ords


def _parasites(catalog: Any, key: str, con) -> tuple:
    """The ords of the parasite titles of this index (library_query_projection.parasite_title), read once per index."""
    cached = getattr(catalog, '_gd_browse_parasites', None)
    if isinstance(cached, tuple) and len(cached) == 2 and cached[0] == key:
        return cached[1]
    from .library_query_projection import parasite_title
    found = tuple(int(o) for o, title in con.execute('SELECT ord, title_fold FROM browse') if parasite_title(title))[:500]
    catalog._gd_browse_parasites = (key, found)
    return found


def browse_catalog_facets(catalog: Any) -> dict:
    """Bounded-memory genre choices from the actual local SQLite browse index.

    The old UI advertised fixed genres (Action, RPG, etc.) even when the source
    did not publish those tags. Return only genres actually present and cache
    the aggregation for the current catalogue revision.
    """
    key = getattr(catalog, '_index_fresh', lambda: None)()
    if not key:
        return {'ok': False, 'genres': [], 'error': tr('Index catalogue indisponible', 'Catalog index unavailable')}
    cached = getattr(catalog, '_gd_browse_facets', None)
    if isinstance(cached, tuple) and cached[0] == key and _browse_path(catalog).is_file():
        return {'ok': True, 'genres': list(cached[1]), 'total_with_genres': cached[2]}
    if not _browse_ready(catalog, key, build=True):
        return {'ok': False, 'genres': [], 'error': tr('Index des filtres en cours de construction', 'Filter index being built')}
    from collections import Counter
    counts = Counter()
    populated = 0
    try:
        with closing(sqlite3.connect(_browse_path(catalog).absolute().as_uri() + '?mode=ro', uri=True, timeout=2)) as conn:
            for (raw,) in conn.execute("select genres_fold from browse where genres_fold != '' and pc = 1"):
                populated += 1
                counts.update(set(x for x in str(raw or '').split(_SEP) if x))
    except SQLITE_ERROR:
        return {'ok': False, 'genres': [], 'error': tr('Index des catégories indisponible', 'Category index unavailable')}
    if catalog._index_fresh() != key:
        return {'ok': False, 'genres': [], 'error': tr('Catalogue modifié pendant la lecture', 'Catalog changed while being read')}
    genres = [genre_names.shown(name) for name, _ in counts.most_common(40)]
    catalog._gd_browse_facets = (key, genres, populated)
    return {'ok': True, 'genres': genres, 'total_with_genres': populated}


def _given(query, state, provider, category) -> tuple:
    return (str(query or '').strip()[:QUERY_MAX].casefold(), str(state) if state in ('all', 'installed', 'available') else 'all',
            str(provider or 'all')[:64], str(category or 'all')[:48])


def browse_catalog_letters(catalog: Any, query: str = '', state: str = 'all', include_stale: bool = True, provider: str = 'all', category: str = 'all') -> dict:
    """« Aller à la lettre »: for each letter the games asked for have, where its first one is by name and how many it has —
    one read of the side table, no page of games."""
    needle, state, provider, category = _given(query, state, provider, category)
    key = getattr(catalog, '_index_fresh', lambda: None)()
    try:
        if key and _browse_ready(catalog, key, build=True):
            clause, args = _asked(needle, state, bool(include_stale), provider, category)
            with closing(_reader(catalog, needle)) as con:
                counts = con.execute('SELECT substr(title_key, 1, 1), COUNT(*) FROM browse' + clause + ' GROUP BY 1 ORDER BY 1', args).fetchall()
            letters, start = {}, 0
            for first, count in counts:
                letters['#' if first == '\x01' else first.upper()] = [start, count]
                start += count
            if catalog._index_fresh() == key:
                return {'ok': True, 'letters': letters, 'total': start}
    except (OSError, SQLITE_ERROR):
        catalog._gd_browse_key = None
    return {'ok': False, 'retryable': True, 'letters': {}, 'total': 0, 'error': tr('Le Catalogue se met à jour. Réessayer dans un instant.', 'The Catalog is updating. Try again in a moment.')}


def browse_catalog_page(catalog: Any, query: str = '', offset: int = 0,
                        limit: int = 36, state: str = 'all', include_stale: bool = True, provider: str = 'all', category: str = 'all', sort: str = '') -> dict:
    """Return lightweight cards only. Index unavailable -> retryable, NO heavy fallback.

    The catalogue file key must match the index file, preventing stale entries when
    a provider sync swaps catalog.json while a client is paging.
    """
    start = _integer(offset, 0, 0, 10_000_000)
    size = _integer(limit, 36, 1, PAGE_MAX)
    needle, state, provider, category = _given(query, state, provider, category)
    include_stale = bool(include_stale)
    sort = str(sort or '')
    key = getattr(catalog, '_index_fresh', lambda: None)()
    def retry():
        return {'ok': False, 'index_ready': False, 'retryable': True,
                'error': tr('Catalogue mis à jour, nouvel essai', 'Catalog updated, trying again'), 'items': [], 'total': 0,
                'offset': start, 'limit': size}
    if not key:
        return {'ok': False, 'index_ready': False, 'retryable': True, 'error': tr('Index catalogue en cours de construction', 'Catalog index being built'),
                'items': [], 'total': 0, 'offset': start, 'limit': size}
    try:
        unfiltered = not needle and state == 'all' and include_stale and provider == 'all' and category == 'all'
        # The first page goes through the side table too, which leaves the console editions out. It is written
        # with the index; built here only once after an update changed its schema (about 2 s for 16 000 games). The
        # direct read stays for a Python without sqlite3 or a table that could not be written.
        if unfiltered and not _browse_ready(catalog, key, build=True):
            with catalog._index_connect() as conn:
                # Rows without an id are never shown: keep the count and the pages aligned.
                total = int(conn.execute("SELECT COUNT(*) FROM games WHERE id != ''").fetchone()[0])
                rows = conn.execute("SELECT json FROM games WHERE id != '' ORDER BY ord LIMIT ? OFFSET ?", (size, start)).fetchall()
            cards = []
            for (raw,) in rows:
                item = json.loads(raw)
                if isinstance(item, dict) and item.get('id'):
                    cards.append(_card(item))
            # A sync may swap catalog.json while a page is being read from SQLite.
            if catalog._index_fresh() != key:
                return retry()
            return {'ok': True, 'index_ready': True, 'items': cards, 'total': total,
                    'offset': start, 'limit': size}
        if _browse_ready(catalog, key, build=True):
            try:
                page = _filtered_page(catalog, key, needle, state, include_stale, provider, category, start, size, sort)
            except SQLITE_ERROR:
                page = None
                catalog._gd_browse_key = None
            if page is not None:
                return page
            if catalog._index_fresh() != key:
                return {'ok': False, 'index_ready': False, 'retryable': True, 'error': tr('Catalogue mis à jour, nouvel essai', 'Catalog updated, trying again'),
                        'items': [], 'total': 0, 'offset': start, 'limit': size}
        # Cursor iteration is bounded in RAM. Do not load an entire 100k-card
        # document, build a second in-memory index or request live provider data.
        cards = []
        total = 0
        with catalog._index_connect() as conn:
            for (raw,) in conn.execute('SELECT json FROM games ORDER BY ord'):
                item = json.loads(raw)
                if not isinstance(item, dict) or not item.get('id'):
                    continue
                if not _is_match(item, needle, state, include_stale, provider, category):
                    continue
                if start <= total < start + size:
                    cards.append(_card(item))
                total += 1
        if catalog._index_fresh() != key:
            return retry()
        return {'ok': True, 'index_ready': True, 'items': cards, 'total': total,
                'offset': start, 'limit': size}
    except (OSError, ValueError, KeyError, RuntimeError, TypeError, SQLITE_ERROR) as exc:
        # Avoid leaking paths/raw content from a corrupt index to Decky UI.
        return {'ok': False, 'index_ready': False, 'error': tr(f'Index catalogue indisponible ({type(exc).__name__})', f'Catalog index unavailable ({type(exc).__name__})'),
                'items': [], 'total': 0, 'offset': start, 'limit': size}


def browse_catalog_page_live(catalog: Any, library: Any, *args) -> dict:
    """RPC entry: the indexed page, its install flags corrected from the live library."""
    page = browse_catalog_page(catalog, *args)
    try:
        return overlay_live_install(page, library.list())
    except Exception:  # never lose a page over the live correction
        return page
