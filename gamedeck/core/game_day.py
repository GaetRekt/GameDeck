"""The day a game came out, by which « Tous les jeux » puts the newest first."""
from .game_year import _year, game_year
from .search_platforms import _add_on_release


def game_day(row):
    """The day it came out, as 20261224: the row's own, else the earliest its releases give in the year most of them say; 0 when
    nothing says it. IGDB writes « 31 December » for a game it only knows the year of: 20260000, after the real days of 2026."""
    year = str(game_year(row))
    own = row.get('release_date') if _year(row.get('release_date')) else row.get('first_release_date')
    sources = row.get('sources') if isinstance(row.get('sources'), list) else []
    said = [own] if _year(own) else [s.get('release_date') for s in sources if isinstance(s, dict) and not _add_on_release(s)]
    days = [int(day[:10].replace('-', '')) for day in said if _year(day) and day[:4] == year]
    real = [day for day in days if day % 10000 != 1231]
    return min(real) if real else int(year) * 10000 if days else 0
