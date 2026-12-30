"""A search of the Catalogue says what was searched, first, and not what only looks like it.

A check searched the merged store: « ocarina » brought Casina (the letters' likeness, 0.62), « halo » put Dahalo
before Halo Infinite (« halo » inside a word, against a whole word). Now a title is ranked by how it holds what was searched
— the same title, then it begins it, then a word of it begins it, then it is inside a word — and only then by the score; a
title that only looks like one word searched (no title holds it) is kept from 0.8 only (a typo: « witchr »).

A search of several words was ranked by the letters' likeness alone — « gran turismo 3 » gave
A-Train: All Aboard! Tourism first, « metroid prime » Metric Racer, « super mario galaxy » put « Super » second and
« twilight princess » « Princess » first. Now each word searched counts: a title holds it whole, or a word of the title begins
with it (half a word, as a number is); a title holding less than half the words is not an answer; among the others the one holding more of them,
whole, in the order they were typed, comes first. ``word_candidates`` adds the titles of the Catalogue holding the words,
which the likeness of the whole text never reached (« Metroid II: Return of Samus » for « metroid prime »).

A title holding one word of two still answered a search of two words, before the titles holding
both in the merged store — « metroid prime » gave AM2R and Raster Prime, « breath of the wild » Breath of Fire IV, « super
mario » « Super », « persona 4 » Persona 3 and 5. Now a title holds every word of a search of two (``needed``), every word but
one of a longer search; a typo is still found by the likeness of the whole text (« metroid prme », 0.96), after the titles
holding the words. ``word_candidates`` looks only at the titles the words' index gives (``catalog_title_index.holding``).

A search of three words or more lets a title miss one of them, never the rarest (``rare``,
``catalog_title_index.rarest``): « kirby forgotten land » gave « The Forgotten Land » and « Elven Rivers: The Forgotten
Lands », titles without « kirby ». And a title that holds nothing of what was searched answers from 0.8 alike only, whatever
the number of words (« ori and the » gave « Riven » and « Rise & Shine »).

The game meant first, by the same rule as the merged store (NovaHome's `searchWords`). « mario » gave Mario Builder and Memes
Mario and none of the great Super Mario: a title beginning with the word went before one holding it, and the games compared
were cut to the first dozen before anything told a known game from a fan's. Now (`order`): the very title; the known games
holding every word, wherever it stands in the name (together as they were typed before apart), the best known first; those nobody recognised or without a picture;
then a word only begun or inside another; then a word missing, a typo; the add-ons last. A known game (`notoriety`) is
one a base of games or Steam names, with its picture; how well known, by the marks players gave it (IGDB) and by how many
releases it has. ``known_candidates`` brings the best known holders of the words, whatever their likeness's place."""
from __future__ import annotations

import heapq
import json
import re
from difflib import SequenceMatcher

from .catalog_title_index import compared_form

LIKENESS = 0.8
TYPO = 0.88   # A title this alike the whole search is a typo of it, whatever words it holds


def tier(title, needle):
    """0 the same, 1 it begins the title, 2 a word of the title begins with it, 3 inside a word, 4 only alike."""
    hay = compared_form(title)
    if not hay or not needle:
        return 4
    if hay == needle:
        return 0
    if hay.startswith(needle):
        return 1
    if f' {needle}' in f' {hay}':
        return 2
    return 3 if needle in hay else 4


_SMALL = {'the', 'and', 'les', 'des', 'une', 'for', 'von', 'der', 'die', 'das'}


def words(query):
    """The words of a search that count: a number, or a word of three letters or more that is not « the », « les »…"""
    return [w for w in compared_form(query).split() if w.isdigit() or (len(w) >= 3 and w not in _SMALL)]


def word_tiers(title, wanted):
    """For each word searched: 0 the title holds it whole, 1 a word of the title begins with it, 2 it does not hold it.
    A number is held whole only (« 3 » is not « 30 »)."""
    have = compared_form(title).split()
    whole = set(have)
    return tuple(0 if w in whole else 1 if not w.isdigit() and any(h.startswith(w) for h in have) else 2 for w in wanted)


def weight(tiers, wanted) -> float:
    """What a title holds of the words searched: a word whole 1, a word that only begins one of its words ½, a number ½ (« 3 »
    alone made « Granny 3 » an answer to « gran turismo 3 »)."""
    return sum(0 if t == 2 else .5 if t == 1 or w.isdigit() else 1 for t, w in zip(tiers, wanted))


def needed(count: int) -> int:
    """How many of ``count`` words searched a title holds to answer: each of one or two words, all but one of more."""
    return count if count <= 2 else count - 1


def enough(tiers, wanted=None) -> bool:
    """Whether a title answers the words searched: it holds ``needed`` of them (whole, or a word of it begins with them), and
    half their weight (a number or a word's start is half a word: « Granny 3 » is no « gran turismo 3 »)."""
    wanted = wanted or ['w'] * len(tiers)
    held = sum(1 for t in tiers if t != 2)
    return held >= needed(len(tiers)) and weight(tiers, wanted) * 2 >= len(tiers)


def typo(row, needle) -> bool:
    """One of the row's names is so alike the whole search that it is a typo of it (« metroid prme »). Never another
    number: « Persona 3 » is no typo of « persona 4 » (the console's first install: 0.89 alike)."""
    numbers = [w for w in needle.split() if w.isdigit()]
    for name in _names(row):
        hay = compared_form(name)
        if (hay and abs(len(hay) - len(needle)) <= 3 and [w for w in hay.split() if w.isdigit()] == numbers
                and SequenceMatcher(None, needle, hay).ratio() >= TYPO):
            return True
    return False


# A title that says it is not the game itself (the merged store's own list)
_NOT_ITSELF = re.compile(r'(?<!\w)(?:hacks?|romhack|demo|démo|teaser|beta|prototype|proto|kiosk|trainer|sampler|bundle|pack|series|unofficial|unlicensed|fan[- ]?game)(?!\w)', re.I)
SERIES = 3   # that many known games hold the words: a file nobody recognised that bears the bare name is no longer in front


def notoriety(marks, releases, named, pictured) -> int:
    """How well known a game is: -1 when no base of games nor Steam names it, or without a picture."""
    try:
        return max(0, int(marks or 0)) + 10 * min(30, max(0, int(releases or 0))) if named and pictured else -1
    except (TypeError, ValueError, OverflowError):
        return -1


def known_game(game) -> int:
    """`notoriety` of a game read in full."""
    said = game.get('enrichment') if isinstance(game.get('enrichment'), dict) else {}
    art = game.get('artwork') if isinstance(game.get('artwork'), dict) else {}
    steam = game.get('store_appid')
    return notoriety(said.get('total_rating_count') or said.get('rating_count'), len(game.get('sources') or []), game.get('igdb_id') or steam,
                     steam or any(art.get(k) for k in ('cover', 'igdb_cover', 'header')))


def order(level, tiers, known, itself, series):
    """The place of a title in the answers, the best first (see the module's notes)."""
    whole = not tiers and level <= 2 or bool(tiers) and not any(tiers)
    if level == 0 and (known >= 0 or not series):
        return 0
    if whole:
        return 1 if known >= 0 and itself else 2
    return 3 if level <= 2 or tiers and 2 not in tiers else 4


def _names(row):
    """The names a row is searched by: its own, the identity's, then its releases' (« GTA V » for Grand Theft Auto V)."""
    out = [row.get('display_title'), row.get('title')]
    for src in (row.get('sources') or [])[:12]:
        if isinstance(src, dict):
            alts = src.get('search_titles') if isinstance(src.get('search_titles'), list) else []
            out += [src.get('title'), *alts[:4]]
    return [str(x) for x in dict.fromkeys(out) if x][:24]


def holds_rare(tiers, wanted, rare) -> bool:
    """The title holds the rarest word searched (whole, or a word of it begins with it); True without one."""
    if not rare or rare not in wanted:
        return True
    return tiers[list(wanted).index(rare)] != 2


def _held(title, needle, wanted):
    """The level of a title and, for the words that count, how it holds each (`word_tiers`)."""
    return tier(title, needle), word_tiers(title, wanted)


def relevant(rows, query, rare='', add_on=lambda row: False):
    needle = compared_form(query)
    if not needle:
        return list(rows or [])
    wanted = words(query)
    many = len(wanted) >= 2
    answers = lambda t: enough(t, wanted) and holds_rare(t, wanted, rare)
    kept = []   # (row, position, level, its words, how much of them, typo)
    for position, row in enumerate(rows or []):
        if not isinstance(row, dict):
            continue
        level, tiers = _held(row.get('display_title') or row.get('title'), needle, wanted)
        if many and level > 2:
            tiers = max((word_tiers(name, wanted) for name in _names(row)), key=lambda t: (answers(t), weight(t, wanted), [-x for x in t]))
            if answers(tiers):
                kept.append((row, position, 3, tiers, False))
            elif typo(row, needle):
                kept.append((row, position, 4, tiers, True))   # after the titles holding the words
        elif level < 4 or float(row.get('score') or 0) >= LIKENESS:   # Whatever the number of words (« ori and the » is one word that counts)
            kept.append((row, position, level, tiers, level == 4 and (not tiers or any(tiers))))
    known = lambda row: int(row.get('notoriety', -1)) if isinstance(row.get('notoriety', -1), int) else -1
    itself = lambda row: bool(_NOT_ITSELF.search(query)) or not _NOT_ITSELF.search(str(row.get('title') or ''))
    held = [(row, level, tiers) for row, _p, level, tiers, alike in kept if not alike]
    series = sum(1 for row, level, tiers in held if known(row) >= 0 and itself(row) and order(level, tiers, 0, True, False) <= 1) >= SERIES
    extra = [bool(add_on(row)) for row, *_rest in kept]
    games = any(not x and not entry[4] for x, entry in zip(extra, kept))   # none: the add-on itself was searched
    ranked = []
    for x, (row, position, level, tiers, alike) in zip(extra, kept):
        place = 5 if alike else order(level, tiers, known(row), itself(row), series)
        if x and games:
            place = 6
        ranked.append(((place, place in (1, 2, 3) and level > 2, -weight(tiers, wanted) if place >= 3 else 0, tiers if place >= 4 else (), -known(row), level, position), row))
    ranked.sort(key=lambda x: x[0])
    return [row for _key, row in ranked]


def word_candidates(owner, query, k=12, rare=''):
    """The Catalogue's titles holding the words of a search of several words (``enough``), best first (``match_title``'s
    rows: what the search answers of a game); [] for one word or without the titles' index."""
    from .catalog_sqlite import MISS
    from .catalog_title_index import _entries, _games, holding
    from .steam_native_match import suggestion
    wanted = words(query)
    if len(wanted) < 2:
        return []
    found = _entries(owner)
    if found is MISS:
        return []
    key, entries = found
    best = []
    for ordinal, _o, hay, _c, _alts in holding(owner, entries, wanted, needed(len(wanted))):
        have = hay.split()
        tiers = word_tiers(hay, wanted)
        if enough(tiers, wanted) and holds_rare(tiers, wanted, rare):
            best.append((-weight(tiers, wanted), tiers, len(have), ordinal))
    top = heapq.nsmallest(max(1, int(k or 12)), best)
    if not top:
        return []
    games = _games(owner, key, [t[3] for t in top])
    if games is MISS:
        return []
    return [suggestion(games[t[3]], round(0.6 + 0.34 * -t[0] / len(wanted), 3)) for t in top]


def _known(owner, ordinals):
    """{ordinal: `notoriety`} of these games, read from the index and remembered for its list of titles; {} without it."""
    from .catalog_title_index import _keep
    entries = getattr(owner, '_title_index', (None, None))[1]
    saved = getattr(owner, '_title_known', None)
    if not saved or saved[0] is not entries:
        saved = (entries, {})
        _keep(owner, '_title_known', saved)
    return read_known(owner, ordinals, saved[1])


def read_known(owner, ordinals, memo):
    """`memo` ({ordinal: `notoriety`}) with those of these games it did not have; {} when the index cannot be read."""
    from .catalog_sqlite import _SQLITE_ERROR
    missing = [o for o in ordinals if o not in memo]
    try:
        with owner._index_connect() as con:
            for at in range(0, len(missing), 500):
                part = missing[at:at + 500]
                for ordinal, raw in con.execute("select ord, json_extract(json, '$.enrichment.total_rating_count', '$.enrichment.rating_count', '$.source_count', '$.igdb_id', "
                                                "'$.store_appid', '$.artwork.cover', '$.artwork.igdb_cover', '$.artwork.header') from games where ord in (" + ','.join('?' * len(part)) + ')', part):
                    total, marks, releases, igdb, steam, *pictures = json.loads(raw)
                    memo[ordinal] = notoriety(total or marks, releases, igdb or steam, steam or any(pictures))
    except (ValueError, TypeError, OSError, AttributeError, _SQLITE_ERROR):
        return {}
    return memo


def known_candidates(owner, query, k=12):
    """The best known games of the Catalogue holding every word searched (whole; begun by one, when too few hold it whole), as
    ``match_title`` gives them."""
    from .catalog_sqlite import MISS
    from .catalog_title_index import _entries, _games, holding
    from .steam_native_match import suggestion
    wanted = words(query)
    if not wanted:
        return []
    k, plain = max(1, int(k or 12)), compared_form(query).split() == wanted   # « ori and the » is not « ori… »

    def held(entries):
        whole, begun = [], []
        for entry in entries:
            have = entry[2].split()
            if all(w in have for w in wanted):
                whole.append(entry[0])
            elif plain and all(w in have or not w.isdigit() and any(h.startswith(w) for h in have) for w in wanted):
                begun.append(entry[0])
        return whole, begun if len(whole) < k else []

    def best(groups, known):
        top = []
        for group in groups:
            top += heapq.nsmallest(k - len(top), (o for o in group if known.get(o, -1) >= 0), key=lambda o: (-known[o], o))
        return top
    found = _entries(owner)
    if found is MISS:   # the catalogue was just written: its parsed copy, as `match_title` does
        rows = owner.live_rows_and_index()[0] if hasattr(owner, 'live_rows_and_index') else []
        groups = held((n, n, compared_form(g.get('title'))) for n, g in enumerate(rows))
        return [suggestion(rows[n], 0.94) for n in best(groups, {n: known_game(rows[n]) for group in groups for n in group})]
    key, entries = found
    groups = held(holding(owner, entries, wanted, len(wanted)))
    top = best(groups, _known(owner, [o for group in groups for o in group]))
    games = _games(owner, key, top) if top else {}
    return [] if games is MISS else [suggestion(games[o], 0.94) for o in top]


__all__ = ['LIKENESS', 'TYPO', 'enough', 'holds_rare', 'known_candidates', 'known_game', 'needed', 'notoriety', 'order', 'read_known', 'relevant', 'tier', 'typo', 'weight', 'word_candidates', 'word_tiers', 'words']
