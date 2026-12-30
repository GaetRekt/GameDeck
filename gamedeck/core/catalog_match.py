"""Catalogue game/release identity matching.

Kept separate from :mod:`catalog_common` so identity safety can evolve without
turning the shared catalogue helpers into another monolith.
"""

from .title_year import names_another_game
from .title_compare import _release_norm, _title_compatible  # noqa: F401 — imported from here by a dozen modules

_STRONG_TITLE_ORIGINS={'steam','steamgriddb','manual'}


def _canonical_game_id(value):
    if not isinstance(value,dict):return ''
    direct=str(value.get('canonical_game_id') or value.get('catalog_identity') or '').strip()
    if direct and not value.get('identity_ambiguous'):return direct
    ids={str(s.get('canonical_game_id') or s.get('catalog_identity') or '').strip() for s in (value.get('sources') or []) if isinstance(s,dict) and not s.get('identity_ambiguous')}
    ids.discard('');return next(iter(ids)) if len(ids)==1 else ''


def trusted_game_title(entry):
    """Return the title used as the fail-closed install/search identity.

    ``source_title`` is historical provider metadata. Once Steam/manual enrichment has
    renamed a card it must never override that trusted title: a poisoned old source title
    was the path that once made a Forza card search and accept Euro Truck releases.
    """
    if not isinstance(entry,dict):return ''
    title=str(entry.get('title') or '').strip();source=str(entry.get('source_title') or '').strip()
    origin=str(entry.get('title_origin') or '').strip().casefold()
    strong=origin in _STRONG_TITLE_ORIGINS or bool(entry.get('store_appid'))
    if title and (strong or (source and not _title_compatible(title,source))):return title
    return source or title or str(entry.get('canonical_title') or '').strip()


def catalog_search_title(entry):
    return trusted_game_title(entry)


def release_matches_game(entry,row):
    """Fail closed when an install/update source visibly belongs to another game."""
    if not isinstance(entry,dict) or not isinstance(row,dict):return False
    if names_another_game(entry,row):return False   # « Nocturne (1999) » among the releases of the 2026 game
    try: ea=int(entry.get('store_appid') or 0);ra=int(row.get('steam_appid') or row.get('store_appid') or 0)
    except Exception:ea=ra=0
    if ea and ra and ea!=ra:return False
    ec,rc=_canonical_game_id(entry),_canonical_game_id(row)
    # The same official store AppID on both sides, or the same catalogue identity: a title may then only add words.
    # With the store AppID alone, it may be written in another script.
    same=bool(ea and ra);known=same or bool(ec and rc and ec==rc)
    trusted=trusted_game_title(entry)
    entry_titles=[]
    for x in (trusted,entry.get('title'),entry.get('source_title'),entry.get('canonical_title')):
        if not str(x or '').strip():continue
        if trusted and x!=trusted and not _title_compatible(trusted,x):continue
        if x not in entry_titles:entry_titles.append(x)
    row_titles=[x for x in (row.get('source_title'),row.get('title'),row.get('identity_title'),row.get('canonical_title')) if str(x or '').strip()]
    primary_row=next((x for x in (row.get('source_title'),row.get('title')) if str(x or '').strip()),'')
    if trusted and primary_row and not _title_compatible(trusted,primary_row,same,known):return False
    compatible=any(_title_compatible(t,r,same,known) for t in entry_titles for r in row_titles)
    # Source rows already attached to a catalogue game may legitimately carry only
    # provider/id/version. With no independent identity evidence there is nothing
    # to contradict, so keep them eligible for update projection. Resolved payloads
    # that expose a title/AppID/canonical ID still go through the fail-closed checks.
    if not row_titles and not rc and not ra:return True
    if ec and rc:
        if ec!=rc:return False
        return compatible if entry_titles and row_titles else True
    if ea and ra and ea==ra:return compatible if entry_titles and row_titles else True
    return compatible if entry_titles and row_titles else False


def release_set_aside(entry):
    """What a card holds that the guard keeps out of its list of releases: how many, and up to three of the titles
    they bear. An empty list said « Aucune source installable » under a tile announcing three sources; the answer
    now says that releases were set aside and under which title. `{}` when nothing was."""
    aside=[row for row in (entry.get('sources') or []) if isinstance(row,dict) and str(row.get('kind') or '').casefold()!='metadata' and not release_matches_game(entry,row)]
    titles=[]
    for row in aside:
        title=str(row.get('source_title') or row.get('title') or '').strip()[:80]
        if title and title not in titles:titles.append(title)
    return {'set_aside':len(aside),'set_aside_titles':titles[:3]} if aside else {}
