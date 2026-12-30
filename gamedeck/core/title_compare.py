"""Whether two titles name the same game — the sanity guard for identities that come from upstream.

Kept apart from :mod:`catalog_match`, which decides with it. Measured on a console's catalogue (1 022 games, 3 368 versions): 7 % of the releases were refused as « another game » though they were the card's
own, and 2.7 % of the games had no release left to install. Five causes, each handled here:

- a title with no Latin letter compared as nothing at all (see :mod:`title_scripts`);
- a version written without its « v » (« Palworld 0.3.10.61184 »);
- a title beginning with a bracketed word, erased whole by the cleaning (« [Herror] Gas Station Case »);
- a one-word title, to which a release only adds words (« Chernobylite: Enhanced Edition », « MadWorld (+Dolphin) »,
  « Teddy Horses » / « HORSES »): accepted when both sides carry the same identity — the official store AppID or the
  catalogue's own — and nothing added reads as a sequel number; two-word titles were already accepted without any
  identifier;
- a card and a release written in two scripts (« 雪落情书时 » / « A Love Letter in Snowfall »): no word can be compared,
  so the official store AppID decides alone, provided both titles carry the same numbers.

A title with words of its own stays another game, whatever the identifiers say: a card the store renamed is not
recognised under its former name (« Pacer » / « Formula Fusion », « X-Blades - HD Upgrade » / « X-Blades HD Gold »).
"""
import re
from functools import lru_cache

from .memory_forget import forgettable

from .release_metadata_identity import normalize_match_name
from .release_metadata_title import clean_release_title, match_title_variant
from .title_scripts import other_letters

_BARE_VERSION = re.compile(r'\s+\d+(?:\.\d+)+\s*$')
# What a release adds around the name of its game: a parenthesis, « + something », a version, a build number.
_DECORATION = re.compile(r'\([^)]*\)?|\s\+.*$|\bv\.?\s?\d[\w.]*|\b(?:v\.?\s?)?build\s?(?:id)?\s*\d+|\b\d+(?:\.\d+)+[a-z]?\b', re.I)


@forgettable
@lru_cache(maxsize=16384)
def _release_norm_text(value):
    cleaned = _BARE_VERSION.sub('', match_title_variant(clean_release_title(value)))
    # The cleaning erases whole a title that begins with a bracketed word: such a title is compared as written.
    return normalize_match_name(cleaned if cleaned.strip() else value).strip()


@forgettable
@lru_cache(maxsize=16384)
def _undecorated(value):
    return frozenset(normalize_match_name(match_title_variant(clean_release_title(_DECORATION.sub(' ', value)))).split())


def _sequel(token):
    return (token.isdigit() and len(token) < 3) or token in ('plus', 'plusplus')


def _release_norm(value):
    # Pure string function, called twice per game on every merge (~1.7 s / 15k games).
    return _release_norm_text(value if isinstance(value, str) else str(value or ''))


def _numbers(title):
    return {token for token in _undecorated(title if isinstance(title, str) else str(title or '')) if token.isdigit()}


OTHER_PRODUCT = frozenset({'vr', 'demo', 'playtest'})


def _title_compatible(left, right, same_store_app=False, same_identity=False):
    """Conservative same-game title check used as a sanity guard for upstream IDs.

    ``same_store_app``: both sides carry the same official store AppID. ``same_identity``: they carry that, or the
    same catalogue identity. With either, a title that only adds words to the other is the same game, even when the
    shorter one is a single word. With the store AppID only, a title written in another script is.
    """
    a, b = _release_norm(left), _release_norm(right)
    other_a, other_b = other_letters(left), other_letters(right)
    if other_a and other_b:
        # Both are written, at least partly, in letters ASCII folding drops: those letters decide first.
        if other_a != other_b: return False
        if a == b: return True
        # The same name, one side adding its Latin one — but not a number: that would be a sequel.
        if not a or not b: return not any(token.isdigit() for token in (a or b).split())
    else:
        if other_a or other_b:
            mine, theirs = (a, b) if other_a else (b, a)
            if all(token.isdigit() for token in mine.split()):
                # One title is written in another script and has no Latin word: nothing can be compared. The store's
                # own AppID then decides alone — an identity the catalogue deduced does not — and both titles must
                # carry the same numbers: a sequel is another game.
                return bool(same_store_app and theirs) and _numbers(left) == _numbers(right)
        if not a or not b: return False
    if a == b: return True
    ta, tb = set(a.split()), set(b.split())
    # « Among Us VR » carried the provider's identity of « Among Us », but the store sells it as
    # another game, unable to play with the first; a demo or a playtest is not the game either. A title that adds one
    # of these words names another product, whatever the identifiers say.
    if (ta ^ tb) & OTHER_PRODUCT: return False
    if min(len(ta), len(tb)) >= 2 and (ta <= tb or tb <= ta): return True
    if same_store_app or same_identity:
        # Both sides are known as the same game: a title that, its decorations set aside, only adds words to the
        # other is — unless what it adds reads as a sequel: a small number (« Portal » / « Portal 2 ») or a plus
        # (« N++ »). A sequel is then judged as it is without any identifier: knowing more never refuses more.
        ua, ub = _undecorated(str(left or '')), _undecorated(str(right or ''))
        if ua and ub and (ua <= ub or ub <= ua) and not any(_sequel(token) for token in ua ^ ub): return True
    union = ta | tb
    return bool(union) and len(ta & tb) / len(union) >= 0.66
