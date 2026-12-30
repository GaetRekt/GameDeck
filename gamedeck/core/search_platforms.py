"""What a search of the merged store answers of each game — its console, its form, its name.

- Its console: the identities whose consoles are not known yet are asked at once (identity_platforms.ask_later) and the
  search waits for them a moment (``WAIT_S``): a first search after a start gave Super Mario Galaxy in « pc » for a minute.
- A recompilation with no identity of its own (« Mario Kart World (v.1.8.0) [mkw-recomp 0.1.13] », bound by its title only)
  is the port of the game of the same name the search found on its console: a « Portage PC » tile beside the Switch 2
  one, never a PC game.
- Its name: the identity's, as most of its releases name it — « God of War Ragnarök », not « God of War Ragnarok:
  Valhalla », the name of one release among 28 (``display_title``; ``title`` stays the Catalogue's).

- An add-on says so: ``add_on`` when every release of the row is one by its source's data (a package of kind « dlc »,
  « language_pack » or « bonus_content », a role of DLC, a release that needs the base game) — never by a word of its title:
  the merged store puts it among the add-ons (« Contenu additionnel », contract nova.stores).
- A game's Steam number, not its soundtrack's: « Inscryption Soundtrack Edition » and « PROHIBEAST: Soundtrack Edition » are
  the game with its music, bound by GameSourceHub to the soundtrack's Steam app (1752910, 4464210). ``steam_game`` gives the
  number of the game of that name in the Catalogue (1092790, 3503790), none when the Catalogue has no such game; « Cyberpunk
  2077: Edgerunners Update » (the whole game, a LinuxRuleZ release named after its update) takes Cyberpunk 2077's.
- The words: a search of several words compares only the titles holding them (``catalog_title_index.holding``).

- A search answers at once: it waited up to 1.5 s (``WAIT_S``) for the consoles of its games asked in the background —
  « ori and the » 1 552 ms, « the witcher » 1 325 ms, « batman » 1 082 ms on the console. A row whose console is not known
  says « platform_pending »; the interface waits for the background pass (``wait_identity_platforms``) and tells the merged
  store by its event (``nova-stores``) when a console arrives.
- An add-on by what the identity is: IGDB's type of the game (« DLC », « Expansion », « Pack »), asked with its consoles
  (``identity_platforms.kind_of``), a Steam app's by its number — the releases' « content_kind » said « full » of nearly
  everything (« Super Neptunia RPG: DLC Bundle »). Never a word of the title. A row whose kind is not known yet says
  « platform_pending » too: its answer may still change.
- Three words or more: a title holds the rarest of them (``catalog_title_index.rarest``): « kirby forgotten land » gave « The
  Forgotten Land » and « Elven Rivers: The Forgotten Lands ».
"""
from __future__ import annotations

import re
from collections import Counter

from .catalog_title_index import compared_form

WAIT_S = 0.0     # A search never waits for a console (it was 1.5 s): the interface is told when one arrives
ANSWER_S = 2.8   # kept for the callers that still give settle_platforms a moment (none in a search)
_RECOMPISH = re.compile(r'\b(?:recomp(?:iled|ilation)?|native\s+port|pc\s+port|decomp(?:iled|ilation)?)\b|\w-recomp\b', re.I)


def _texts(row):
    out = [str(row.get('title') or '')]
    for src in row.get('sources') or []:
        if isinstance(src, dict):
            out += [str(src.get(k) or '') for k in ('title', 'release_title') if src.get(k)]
    return out


def identity_title(row) -> str:
    """The identity's name as its releases give it ('' when it is the row's title, or none): the name most of them give —
    or, when a name of fair weight (a quarter of them, two at least) begins it, that shorter one: 17 releases of Steam app
    2322010 say « God of War Ragnarok: Valhalla » (the free expansion in the package), 11 « God of War Ragnarök », the name of
    the game; written as most releases of that name write it (with its « ö »)."""
    if not isinstance(row, dict):
        return ''
    from .identity_platforms import alias_of
    alias = alias_of(row) or str(row.get('identity') or '') or str(row.get('canonical_game_id') or '')
    forms, spelled = Counter(), {}
    for src in row.get('sources') if isinstance(row.get('sources'), list) else []:
        if not isinstance(src, dict):
            continue
        bound = src.get('canonical_game_id') or src.get('catalog_identity')
        name = str(src.get('display_title') or src.get('identity_title') or src.get('canonical_title') or '').strip()
        form = compared_form(name)
        if form and (not alias or not bound or bound == alias):
            forms[form] += 1
            spelled.setdefault(form, Counter())[name] += 1
    if not forms:
        return ''
    total = sum(forms.values())
    form = forms.most_common(1)[0][0]
    if forms[form] * 2 <= total and not any(f != form and form.startswith(f + ' ') for f in forms):
        return ''   # no name most of them give, and none that begins it
    weight = max(2, total / 4)
    while True:
        shorter = [f for f, n in forms.items() if n >= weight and f != form and form.startswith(f + ' ')]
        if not shorter:
            break
        form = min(shorter, key=len)
    if form == compared_form(row.get('title')):
        return ''
    return spelled[form].most_common(1)[0][0]


def _steam(row) -> bool:
    try:
        return int(row.get('store_appid') or 0) > 0
    except (TypeError, ValueError, OverflowError):
        return False   # a malformed number (an old catalogue): not a Steam app


def borrow_console(rows):
    """A recompilation left on « pc » takes the console of the game of the same name in the same answer, as its port."""
    placed = {}
    for row in rows:
        if isinstance(row, dict) and row.get('platform') not in (None, '', 'pc'):
            placed.setdefault(compared_form(row.get('display_title') or row.get('title')), row)
    out = []
    for row in rows:
        if (isinstance(row, dict) and (row.get('platform') or 'pc') == 'pc' and not _steam(row)
                and any(_RECOMPISH.search(t) for t in _texts(row))):
            twin = placed.get(compared_form(row.get('display_title') or row.get('title')))
            if twin is not None:
                row = {**row, 'platform': twin['platform'], 'platform_kind': 'port', 'identity': twin.get('identity') or row.get('identity') or ''}
                row.pop('platform_pending', None)
        out.append(row)
    return out


def settle_platforms(app, rows, origin_platform, wait=WAIT_S):
    from .identity_platforms import alias_of, ask_later, identity_key, one_per_identity, pending, settle
    rows = [dict(x) for x in rows if isinstance(x, dict)]
    waiting = {alias_of(x) for x in rows if pending(x)} - {''}
    ask_later(app)
    if waiting and wait and wait > 0:
        settle(sorted(waiting), wait)   # what is known by then is said now; the rest says « platform_pending »
        rows = [{**x, **dict(zip(('platform', 'platform_kind'), origin_platform(x)))} if alias_of(x) in waiting else x for x in rows]
    for x in rows:
        name = identity_title(x)
        if name:
            x['display_title'] = name
        x.setdefault('identity', identity_key(x))
        if pending(x):
            x['platform_pending'] = True
        else:
            x.pop('platform_pending', None)
    rows = borrow_console(rows)
    return one_per_identity(rows)


ADD_ON_KINDS = frozenset({'dlc', 'language_pack', 'bonus_content'})


def _add_on_release(src) -> bool:
    kind = {str(src.get(k) or '').strip().casefold().replace('-', '_') for k in ('package_type', 'content_kind')}
    role = str(src.get('content_role') or '').strip().casefold().replace('-', '_').split('_')
    return bool(kind & ADD_ON_KINDS) or 'dlc' in role or (src.get('requires_base_game') is True and src.get('includes_base_game') is not True)


def add_on(row) -> bool:
    """Whether a row is a downloadable content: its identity's type by IGDB (« DLC », « Expansion », « Pack »), or
    every release says so by its source's data (a row without releases, a card of the online catalog: its own fields)."""
    if not isinstance(row, dict):
        return False
    from .identity_platforms import is_add_on_kind, kind_key, kind_of
    if is_add_on_kind(kind_of(kind_key(row))):
        return True
    sources = [s for s in row.get('sources') or [] if isinstance(s, dict)] if isinstance(row.get('sources'), list) else []
    return all(_add_on_release(s) for s in sources) if sources else _add_on_release(row)


_SOUNDTRACK = re.compile(r'^(?P<base>.+?)[\s:–—-]+(?:with\s+)?(?:(?:the\s+)?original\s+)?(?:soundtrack|ost)\s+edition$', re.I)
_UPDATE = re.compile(r'^(?P<base>.+?)(?::\s+[^:()]+?\s+update|\s*\((?:[^()]*\s)?update\))$', re.I)


def steam_game(app, row):
    """The Steam number of the game a row is an edition of (its soundtrack's edition, its update's name), from the game of that
    title in the Catalogue: (True, number) — number 0 when a soundtrack's edition has no game there (its own number is the
    soundtrack's) —, or (False, None) for any other row."""
    from .catalog_title_index import exact_title
    title = str((row or {}).get('title') or '').strip()
    match, music = _SOUNDTRACK.match(title), True
    if not match:
        match, music = _UPDATE.match(title), False
    if not match:
        return False, None
    base = exact_title(getattr(app, 'catalog', None), match.group('base').strip(' :–—-'))
    try:
        number = int((base or {}).get('store_appid') or 0)
    except (TypeError, ValueError, OverflowError):
        number = 0
    if 0 < number < 0x80000000:
        return True, number
    return (True, 0) if music else (False, None)


def mark_editions(app, rows, rev=None):
    """``add_on`` and ``steam_game`` on the rows of an answer (see the module's notes). A row whose identity's
    kind was never asked wishes it (asked in the background) and says its answer may change (« platform_pending »)."""
    from .identity_platforms import ask_later, kind_key, kind_of, want
    from .adult_content import adult_content
    out, wished = [], False
    for row in rows:
        if isinstance(row, dict):
            row = dict(row)
            if add_on(row):
                row['add_on'] = True
            if adult_content(row):
                row['adult'] = True   # The search's answer is marked as the browse page's
            known, number = steam_game(app, row)
            if known:
                row['steam_game'] = number
            key = kind_key(row)
            if key and kind_of(key) is None:
                want(key)
                wished = True
                row['platform_pending'] = True
        out.append(row)
    if wished:
        ask_later(app)
    from .identity_platforms import revision
    rev = revision() if rev is None else rev
    for row in out:
        if isinstance(row, dict) and row.get('platform_pending'):
            row['platform_revision'] = rev   # what the background pass knew: the interface is told of what arrives after
    return out


def search_rows(app, match_title, q, limit=12, wait=True):
    """``search_catalog``: the likeness search of the index's titles, no console edition (ROMDeck's), the titles
    holding the words searched, ranked by them, each game on its console."""
    from .console_editions import console_only
    from .origin_platform import origin_platform
    from .catalog_title_index import rarest
    from .identity_platforms import revision
    from .search_relevance import LIKENESS, known_candidates, needed, relevant, word_candidates, words
    rev = revision()   # Before anything is read — what arrives after is told to the interface
    most = max(1, min(50, int(limit or 12)))
    wanted = words(q)
    # The titles holding the words (one of two: a typo of the other is still found by the likeness)
    least = needed(len(wanted)) - (1 if len(wanted) == 2 else 0)
    # one word of five letters or more: a title holding it scores 0.94, one that does not is an answer from LIKENESS only
    # (search_relevance.relevant) — nothing under it is compared (« castlevania »: 0.44 s on the console, every title)
    # Every search — the titles holding what was searched, and those LIKENESS alike (the others are dropped by
    # ``relevant``); a search of three words or more: the rarest of them is held (« kirby forgotten land »)
    above = LIKENESS - 1e-4
    rare = rarest(app.catalog, wanted)
    found = match_title(app.catalog, q, max(5, int(limit or 12)), words=wanted, least=least, above=above).get('suggestions') or []
    seen = {x.get('id') for x in found}
    found += [x for x in word_candidates(app.catalog, q, max(12, most), rare) if x.get('id') not in seen]
    seen |= {x.get('id') for x in found}
    found += [x for x in known_candidates(app.catalog, q, 3 * max(12, most)) if x.get('id') not in seen]   # The great ones, before the cut (more than asked: a game under two rows becomes one)
    rows = [{**x, **dict(zip(('platform', 'platform_kind'), origin_platform(x)))} for x in found if not console_only(x)]
    # No wait — what is known is said now, the rest is told when it arrives (``wait`` is kept for the callers)
    return mark_editions(app, settle_platforms(app, relevant(rows, q, rare, add_on)[:most], origin_platform, 0), rev)


def mark_borrowed(app, value, depth=0):
    """``steam_game`` on the cards of a page, as on a search's: « Cyberpunk 2077: Edgerunners Update » said IGDB's genres of
    the update in the Catalogue and Steam's of the game in the merged store."""
    if depth > 6:
        return value
    if isinstance(value, list):
        for item in value:
            mark_borrowed(app, item, depth + 1)
    elif isinstance(value, dict) and 'title' in value and ('store_appid' in value or 'platforms' in value):
        try:known, number = steam_game(app, value) if isinstance(value['title'], str) else (False, None)
        except Exception:known, number = False, None   # noqa: BLE001 — the index away: the page is shown all the same
        if known:
            value['steam_game'] = number
    elif isinstance(value, dict):
        for item in value.values():
            if isinstance(item, (dict, list)):
                mark_borrowed(app, item, depth + 1)
    return value


__all__ = ['ADD_ON_KINDS', 'ANSWER_S', 'WAIT_S', 'add_on', 'borrow_console', 'identity_title', 'mark_borrowed', 'mark_editions', 'search_rows',
           'settle_platforms', 'steam_game']
