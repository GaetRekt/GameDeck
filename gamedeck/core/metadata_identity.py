"""Metadata-search identity helpers.

Keep display/source titles intact while producing conservative aliases for Steam,
SteamGridDB and IGDB.  These helpers deliberately remove transport/repack noise but
never mutate the catalogue title by themselves.
"""
from __future__ import annotations
import re
from .release_metadata_title import clean_release_title, match_title_variant
from .release_metadata_identity import normalize_match_name

_BUILD_ONLINE_PAREN = re.compile(
    r"\s*\(\s*(?:build|version|ver\.?|v\.?)\s*[0-9A-Za-z._+-]+(?:\s*\+\s*(?:online(?:[- ]?fix)?|multiplayer))?\s*\)\s*$",
    re.I,
)
_BUILD_ONLINE_SUFFIX = re.compile(
    r"\s+(?:build\s+[0-9A-Za-z._+-]+)(?:\s*\+\s*(?:online(?:[- ]?fix)?|multiplayer))?\s*$",
    re.I,
)
_ONLINE_SUFFIX = re.compile(r"\s*\+\s*(?:online(?:[- ]?fix)?|multiplayer)\s*$", re.I)
_MATCH_EDITION_SUFFIX = re.compile(
    r"\s+(?:goty|premium|deluxe|ultimate|complete|definitive|gold|collector(?:'|’)?s?|"
    r"game\s+of\s+the\s+year|hd\s+remaster(?:ed)?|remaster(?:ed)?)(?:\s+edition)?\s*$",
    re.I,
)
_SPACE = re.compile(r"\s+")


def _clean_alias(value: str) -> str:
    s = str(value or '').replace('_', ' ').strip()
    s = _BUILD_ONLINE_PAREN.sub('', s)
    s = _BUILD_ONLINE_SUFFIX.sub('', s)
    s = _ONLINE_SUFFIX.sub('', s)
    return _SPACE.sub(' ', s).strip(' -–—:._')


def metadata_search_titles(entry_or_title, limit=10):
    """Return conservative provider-query aliases, best candidate first.

    Suffixes such as ``(Build 22630456 + Online)``, ``Premium`` and ``GOTY`` are
    useful source traits but poor metadata-search identity.  They are retained in
    the catalogue and only removed in this search-only list.
    """
    values=[]
    if isinstance(entry_or_title, dict):
        e=entry_or_title
        values.extend([e.get('title'), e.get('source_title'), e.get('identity_title'), e.get('release_title')])
        for src in e.get('sources') or []:
            if not isinstance(src,dict):continue
            values.extend([src.get('title'),src.get('identity_title'),src.get('release_title')])
            values.extend(src.get('search_titles') or [])
    else:values.append(entry_or_title)
    out=[];seen=set()
    def add(v):
        v=_SPACE.sub(' ',str(v or '').strip())
        key=v.casefold()
        if v and key not in seen:seen.add(key);out.append(v)
    for raw in values:
        if not raw:continue
        cleaned=_clean_alias(raw);release=_clean_alias(clean_release_title(raw))
        # Query clean identities before noisy literals. Edition labels are useful for
        # display, but autocomplete providers frequently index only the base product.
        add(_MATCH_EDITION_SUFFIX.sub('',match_title_variant(release)).strip(' -–—:._'))
        add(match_title_variant(release))
        add(_MATCH_EDITION_SUFFIX.sub('',match_title_variant(cleaned)).strip(' -–—:._'))
        add(match_title_variant(cleaned))
    for raw in values:add(raw)
    return out[:max(1,int(limit or 10))]


def artwork_search_titles(entry_or_title, limit=12):
    """Aliases for artwork lookup, including one cautious subtitle fallback.

    The fallback is never used to bind a Steam AppID/title. It only gives artwork
    providers a chance to reuse the base game's media for DLC/edition-like labels.
    """
    out=metadata_search_titles(entry_or_title,limit)
    extra=[]
    for title in out[:4]:
        m=re.match(r"^(.{8,}?)\s+[-–—]\s+(.{3,})$",title)
        if m and len(normalize_match_name(m.group(1)).split())>=2:extra.append(m.group(1).strip())
    seen={x.casefold() for x in out}
    for value in extra:
        if value.casefold() not in seen:out.append(value);seen.add(value.casefold())
    return out[:max(1,int(limit or 12))]


def metadata_identity_report(entry):
    entry=dict(entry or {});titles=metadata_search_titles(entry,10);art_titles=artwork_search_titles(entry,12)
    title=str(entry.get('title') or '')
    return {
        'original_title':title,
        'source_title':str(entry.get('source_title') or ''),
        'normalized_title':normalize_match_name(titles[0] if titles else title),
        'aliases':titles,
        'artwork_aliases':art_titles,
        'store_appid':int(entry.get('store_appid') or 0),
        'steam_appid':int(entry.get('steam_appid') or 0),
        'sgdb_game_id':entry.get('sgdb_game_id') or '',
        'artwork_keys':sorted(k for k,v in dict(entry.get('artwork') or {}).items() if v),
    }
