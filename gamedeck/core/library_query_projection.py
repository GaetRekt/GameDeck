"""Shared library filtering and stable sort keys for resident/SQLite rows."""
import re

from .versioning import version_key

# « Tous les jeux du Catalogue » began with « !"Time Lock VR-1"! » and « "Life" not found; » — a
# title wrapped in signs, or a scraper's error left as a title, sorted before « A ». Such a title goes after the others; a
# title's leading signs never decide its place (« .hack//G.U. » is under H).
_LEADING_SIGNS = re.compile(r"^[\W_]+", re.U)
_WRAPPED = re.compile(r'^[!#*~^|]*["“].+["”][!#*~^|;]*$', re.S)   # a title in quotes; « [REC] », « !Anyway! » are games
# « Anode Heart: Layer Null » is a game — an error is the whole title (« "Life" not found; », a
# lone « null »), never a title whose last word happens to be « Null » or « None »
_ERROR = re.compile(r'^\s*(?:["“][^"”]*["”]\s+(?:not found|introuvable)|undefined|null|none|n/a|nan)\s*[;.]?\s*$', re.I)


def parasite_title(title) -> bool:
    """A title no person gave a game: empty once its signs are gone, wrapped in signs, or an error message."""
    text = str(title or '').strip()
    return not _LEADING_SIGNS.sub('', text) or bool(_WRAPPED.match(text)) or bool(_ERROR.match(text))


def title_key(title) -> str:
    """A title as it is sorted: its leading signs left out, case-folded."""
    return _LEADING_SIGNS.sub('', str(title or '').strip()).casefold()


def order_rank(row) -> tuple:
    """What comes before the chosen order, whatever its direction: the installed games first, the parasite titles last."""
    return (0 if row.get('installed') else 1, 1 if parasite_title(row.get('title')) else 0)


def project_row(e, prefs, q, filters, lib_get):
    pref = dict(prefs.get(e.get('id')) or {})
    if q and q not in str(e.get('title') or '').casefold(): return None
    if filters.get('installed') is True and not e.get('installed'): return None
    if filters.get('installed') is False and e.get('installed'): return None
    if filters.get('updates') and not e.get('update_available'): return None
    if filters.get('favorite') and not pref.get('favorite'): return None
    if filters.get('hidden') is True and not pref.get('hidden'): return None
    if filters.get('hidden') is False and pref.get('hidden'): return None
    if not filters.get('include_hidden') and pref.get('hidden'): return None
    category = str(filters.get('category') or '').strip().casefold()
    if category and str(pref.get('category') or '').casefold() != category: return None
    provider = str(filters.get('provider') or '')
    if provider and not any(str(s.get('provider') or '') == provider for s in (e.get('sources') or [])): return None
    runner = str(filters.get('runner') or '')
    game = lib_get(e.get('installed_game_id')) if e.get('installed_game_id') else None
    if runner and str((game or {}).get('runner') or '') != runner: return None
    try: size = int((game or {}).get('installed_size') or (game or {}).get('size') or 0)
    except Exception: size = 0
    return {**e, 'prefs': pref, 'runner': (game or {}).get('runner'),
            'install_dir': (game or {}).get('install_dir'), 'library_size': size,
            'favorite': bool(pref.get('favorite')), 'hidden': bool(pref.get('hidden')),
            'category': pref.get('category') or ''}


def sort_key(sort, x):
    if sort == 'title': return title_key(x.get('title'))
    if sort == 'provider': return str(((x.get('sources') or [{}])[0]).get('provider') or '')
    if sort == 'size': return int(x.get('library_size') or 0)
    if sort == 'version': return version_key(x.get('installed_version')) or ()
    if sort == 'last_played': return int(x.get('last_played') or 0)
    if sort == 'installed_at': return int(x.get('installed_at') or 0)
    return int(x.get('updated_at') or x.get('synced_at') or 0)
