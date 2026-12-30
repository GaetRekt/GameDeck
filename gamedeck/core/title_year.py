"""Whether a release matched to a game by its title alone is that game, by the years both sides know.

GameSourceHub names a release's game, and says how it found it. « Fable », five releases put online from 2008 to 2021, was
matched by its title alone to the Fable announced for 2027: the store offered 136 to 429 MB of a game nobody has
yet. Nothing but the title said it, and the years say the contrary.

What each side knows of its year:

- the game: the date of its identity;
- the release: the year its own name says (« Nocturne (1999) », « Turok 2008 »), else the day its site put it online: a
  game cannot come out after its own files.

A year without its brackets is one only when the source wrote it after the very name of the game (« Turok 2008 », matched to
« Turok »). « Cyberpunk 2077 », « FIFA 2005 » or « Anno 1800 » is the name of the game itself: nothing was added to it.

A year of margin. Counted on a console's catalogue (127 306 releases of 52 794 games), and what is left
alone on purpose:

- an identity found by more than the title (its Steam number, a family of titles, a reviewed answer): never judged here;
- a year LATER than the game's: a console's game that came to the PC (« Returnal (2023) », 2021);
- the day online against a game already out: half of those are the same game sold again on Steam years later
  (« Noctropolis », « Rewrite », « Hamsterball »), or played since its early access (« 30XX »). Only a game still to come
  cannot have been online for years;
- a version tried before the game is out (« 0.20.9 », « Build 31122020 », « Early Access », a beta): that game itself.
"""
import re
from datetime import date

from .steam_live_names import name_year, plain

MARGIN_DAYS = 366
# How the identity was found (its first word, before what confirmed it by its own numbers): the title and nothing else.
_TITLE_ALONE = frozenset({
    'title_only', 'steam_global_exact_lookup_title', 'steam_global_variant_lookup_title', 'steam_store_exact_search',
    'lookup_title_identity_propagation', 'igdb_exact_lookup_title', 'igdb_fallback_exact_title', 'igdb_high_confidence_title',
    'igdb_alternative_name_exact', 'igdb_alias_exact_title', 'pcgw_exact_title', 'wikidata_exact_title'})
_TRIED_EARLY = re.compile(r'\b(?:early access|alpha|beta|demo|playtest|prototype|preview|build)\b', re.I)

_LAST_YEAR = re.compile(r'(?<=\S)\s+((?:19|20)[0-9]{2})\s*$')


def _day(value):
    found = re.match(r'(\d{4})-(\d{2})-(\d{2})', value) if isinstance(value, str) else None
    try:
        return date(int(found[1]), int(found[2]), int(found[3])) if found else None
    except ValueError:
        return None


def _by_title(row):
    return str(row.get('identity_match_method') or '').split('+')[0] in _TITLE_ALONE


def _early(row):
    version = str(row.get('version') or '').strip().lstrip('vV. ')
    return bool(version.startswith('0') or re.search(r'\d{6}', version) or _TRIED_EARLY.search(f"{row.get('release_title') or ''} {version}"))


def _year_after_the_name(row):
    """The year a source wrote after the name of the game its release is (« Turok 2008 », of « Turok »), 0 without one."""
    year = _LAST_YEAR.search(str(row.get('title') or ''))
    return int(year[1]) if year and plain(row['title']) == f"{plain(row.get('identity_title'))} {year[1]}" else 0


def _names_another_year(row, entry=None):
    """Its own name says a year, more than one before the game's (the entry's when the release does not say the game's date).
    One that does not say how its game was found has nothing but its name to be judged by."""
    if not isinstance(row, dict) or (row.get('identity_match_method') and not _by_title(row)):
        return False
    said = name_year(row.get('identity_title')) or name_year(row.get('title')) or _year_after_the_name(row)
    if not said:
        return False
    from .game_year import game_year
    game = _day(row.get('release_date'))
    year = game.year if game else game_year(entry or {})
    return bool(year) and year - said > 1


def _online_too_soon(row, today):
    """Online more than a year before a game that is not out yet, and no version tried early."""
    if not isinstance(row, dict) or not _by_title(row):
        return False
    game = _day(row.get('release_date'))
    if not game or game <= today or _early(row):
        return False
    online = [day for day in (_day(row.get(key)) for key in ('source_added_at', 'upload_date', 'published_at')) if day]
    return bool(online) and (game - min(online)).days > MARGIN_DAYS


def names_another_game(entry, row):
    """Whether a release says by its name it is another game than the entry's other releases (« Nocturne (1999) » among those
    of the 2026 game). An entry whose releases all say it keeps them: there is no other game to protect.

    The list of releases asked when the player installs says neither how the game was found nor its date: such a row is known
    by its id, the entry's own copy of that release says them. One the entry has no copy of takes the date of the entry."""
    if not isinstance(row, dict):
        return False
    sources = entry.get('sources') if isinstance(entry, dict) and isinstance(entry.get('sources'), list) else []
    if row.get('id') and not row.get('identity_match_method'):
        row = next((source for source in sources if isinstance(source, dict) and source.get('id') == row['id']), row)
    if not _names_another_year(row, entry if sources else None):
        return False
    return any(isinstance(source, dict) and not _names_another_year(source) for source in sources)


def other_game(entry, today=None):
    """Whether an entry carries the identity of a game not out yet that none of its releases can be. Never a game the player
    has, nor one whose Steam number was chosen by hand."""
    sources = entry.get('sources') if isinstance(entry, dict) else None
    if not isinstance(sources, list) or not sources or entry.get('installed') or entry.get('adopted_shortcut'):
        return False
    first = sources[0]
    # one look for the 52 000 games whose date is past
    if not isinstance(first, dict) or str(first.get('release_date') or '')[:10] <= str(today or date.today()):
        return False
    if entry.get('store_appid') and str(entry['store_appid']) != str(first.get('steam_appid') or ''):
        return False
    today = today or date.today()
    return all(_online_too_soon(source, today) for source in sources)


def as_known(entry):
    """The entry as a page may show it: of such a game only its name and its releases are known, the date, the makers, the
    text and the pictures are the coming game's. The entry itself when it is any other."""
    if not other_game(entry):
        return entry
    borrowed = ('release_date', 'artwork', 'steam_appid', 'igdb_id', 'external_ids', 'canonical_game_id', 'catalog_identity',
                'developers', 'publishers', 'genres', 'platforms')
    return {**entry, 'other_game': True, 'identity_unreliable': True, 'identity': '', 'store_appid': None, 'igdb_id': None, 'external_ids': {},
            'description': '', 'artwork': {}, 'artwork_meta': {}, 'enrichment': {'name': entry.get('title')},
            'sources': [{key: value for key, value in source.items() if key not in borrowed} if isinstance(source, dict) else source
                        for source in entry.get('sources') or []]}


def none_to_install(catalog, cards, today=None):
    """A card of the online catalogue for a game not out yet, whose only versions are another game's: no version at all, and
    the lists of games to install leave it out, as they do any game without a source."""
    from .catalog_common import stable_catalog_id
    for card in cards:
        if str(card.get('release_date') or '')[:10] <= str(today or date.today()) or not card.get('source_count') or card.get('installed'):
            continue
        if other_game(catalog.get(stable_catalog_id(f"explicit:{card.get('id')}")), today):
            card.update(source_count=0, sources=[], other_game=True)
            card.pop('size', None)


__all__ = ['as_known', 'names_another_game', 'none_to_install', 'other_game']
