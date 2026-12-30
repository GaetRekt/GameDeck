"""The year a game came out, as its releases say it: the one most of them give, the earliest on a tie (the interface's
storeSourceFacts.yearOf). A card of the store has no releases: it carries the year, by which an older game and its remake are
told apart."""
import re
from collections import Counter


def _year(value):
    found = re.match(r'(\d{4})-\d{2}-\d{2}', value) if isinstance(value, str) else None
    return int(found.group(1)) if found and 1950 <= int(found.group(1)) <= 2100 else 0


def mixed_years(row):
    """Whether the releases of one entry name two games of its name (« Resident Evil 2 (2019) » and « Resident Evil 2 (1999) »):
    nobody knows which of them it is, so neither its name nor its date says a year (storeSourceFacts.mixedYears)."""
    from .steam_live_names import name_year
    from .search_platforms import _add_on_release
    sources = row.get('sources') if isinstance(row.get('sources'), list) else []
    said = [y for y in (name_year(s.get('identity_title') or s.get('title')) for s in sources if isinstance(s, dict) and not _add_on_release(s)) if y]
    return bool(said) and max(said) - min(said) > 1


def game_year(row):
    """0 when nothing says it."""
    own = _year(row.get('release_date')) or _year(row.get('first_release_date'))
    if own:
        return own
    from .search_platforms import _add_on_release
    sources = row.get('sources') if isinstance(row.get('sources'), list) else []
    said = Counter(_year(s.get('release_date')) for s in sources if isinstance(s, dict) and not _add_on_release(s))
    said.pop(0, None)
    return min(said, key=lambda y: (-said[y], y)) if said else 0


__all__ = ['game_year', 'mixed_years']
