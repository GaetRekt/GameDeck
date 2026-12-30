"""The game of the local catalogue behind a card of the online one: what `get_catalog_entry` answers for a shelf's key."""
import re

from .catalog_common import stable_catalog_id
from .discovery_catalog_binding import igdb_binding_matches
from .title_year import as_known, other_game

CARD_KEY = re.compile(r'(?:pc:)?(steam|igdb):([1-9][0-9]{0,9})|pc:title:[a-f0-9]{16}')


def _is_the_card(row, canonical, number):
    if not isinstance(row, dict) or not row.get('id') or other_game(row):return False
    if not number:return igdb_binding_matches(row, canonical)
    try:same = int(row.get('store_appid') or 0) == number
    except (TypeError, ValueError, OverflowError):same = False
    return same and not row.get('identity_unreliable') and (not row.get('stale') or bool(row.get('installed')))


def entry_of_card(catalog, key):
    """The game of the local catalogue a card of the online catalogue is, by the card's own key (« pc:igdb:1077 »,
    « pc:steam:620 », « pc:title:… », « steam:620 »): Découvrir asks the facts of a shelf's games by that key.

    Never by a title: the catalogue names a game after its identity, so one read of the index finds it, else the index of
    the Steam numbers. The game must then carry that very identity (every release of it for IGDB's, its Steam number for
    Steam's), or the answer is None."""
    said = CARD_KEY.fullmatch(key) if isinstance(key, str) else None
    if not said:return None
    canonical = f'pc:{said[1]}:{said[2]}' if said[1] else key
    number = int(said[2]) if said[1] == 'steam' else 0
    row = catalog.get(stable_catalog_id('explicit:' + canonical))
    if number and not _is_the_card(row, canonical, number):row = catalog.by_store_appid(number)
    if not _is_the_card(row, canonical, number):return None
    row = catalog.reconcile(str(row['id']))
    return row if _is_the_card(row, canonical, number) else None


def catalogue_entry(catalog, key):
    """``get_catalog_entry``: a game of the catalogue by its own id, else the one a card of the online catalogue is."""
    return entry_of_card(catalog, key) if isinstance(key, str) and CARD_KEY.fullmatch(key) else as_known(catalog.reconcile(key))
