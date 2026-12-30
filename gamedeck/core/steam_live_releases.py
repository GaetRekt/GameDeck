"""What the Catalogue's own releases say of the game of a Steam number (steam_live_number.decide): its names and its year."""
from collections import Counter

from .game_year import game_year
from .steam_live_names import bare


def releases(app):
    """(the names several releases of a Steam number give, « Hitman 3 » and « HITMAN World of Assassination »; the year they
    give, 0 unknown): two functions of the number, the index read once for each."""
    known = {}

    def said(aid):
        if aid not in known:
            try:
                entry = app.catalog.by_store_appid(aid) or {}
            except Exception:  # noqa: BLE001 — the index away: Steam alone decides
                entry = {}
            names = Counter(bare(s.get('identity_title') or s.get('title')) for s in entry.get('sources') or [] if isinstance(s, dict))
            known[aid] = {name for name, n in names.items() if name and n > 1}, game_year(entry)
        return known[aid]
    return (lambda aid: said(aid)[0]), (lambda aid: said(aid)[1])
