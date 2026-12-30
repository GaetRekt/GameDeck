"""The Steam game of a catalogue row as Steam's store tells it today: the number Steam still sells the game under, its name as
Steam writes it and its store genres in Steam's language — what every door of the console's store (the Catalogue's sheet, its
tiles, the merged store's nova.stores) reads for the same game.

A catalogue row may keep a Steam number Steam has given to something else since: Black Ops 6 was matched to 2933620, which
Steam's page now names « Call of Duty® » (its launcher), while its store answers 4384550 for « Call of Duty®: Black Ops 6 ».
The page of the number is read (appdetails, in Steam's language): when it answers with a name of the same game, the number
stands; when its name is another game's, or the page is gone, Steam's search is asked for the title and a result of exactly
that name, whose own page answers with it, is the game's number — none (0) when Steam has no such game. Text and numbers
only, read-only requests; never an install, never a write to the catalogue.

The name the page gives may also be one the releases of the row give (« Hitman 3 » is sold as « HITMAN World of
Assassination »): the number stands then too (``named``). A row without a number is looked for by its name and its year: ONE
game of exactly that name, out the same year or sold again within a collection (« NINJA GAIDEN Σ [NINJA GAIDEN: Master
Collection] », 2007 and 2021) — an older game never takes its remake's number.

What Steam said is kept 12 hours, on disk too: a reload of the plugin asked everything again, and the first page of the
store waited up to 25 seconds for it. Three requests run at once, each still 0.25 s after the one before; a call stops asking
after CALL_S or two failures in a row, and says what it knows — the rest is asked by the next one."""
import re
import threading
import time
import urllib.parse

from .secure_fetch import fetch_json
from .steam_live_kept import KEEP_S, _cache, _file, _keep, _lock, _read_file, _write_file, keep_in, together  # noqa: F401
from .steam_live_names import bare, name_year, one_more, plain, same_game, sold_again, with_greek
from .steam_store_items import country

PAGE = 'https://store.steampowered.com/api/appdetails?'
SEARCH = 'https://store.steampowered.com/api/storesearch/?'
MISS_S = 120             # a failed reading tried again after that
AT_ONCE = 3              # requests waiting for Steam at the same time
CALL_S = 12.0            # a call starts no other game after that
FAILURES = 2             # in a row: Steam is not answering, the call stops there
GAP_S = 0.25             # between two requests (Steam's store allows some 200 in five minutes)
ASK_MOST = 24            # games read in one call

_gate = threading.Lock()
_asking = {}             # the same keys, while they are asked: the event of the answer
_next = [0.0]


def _get(url, most=2 * 1024 * 1024):
    with _gate:   # its turn is taken here, waited for and used outside: a slow answer holds up nobody
        now = time.monotonic()
        turn = max(now, _next[0])
        _next[0] = turn + GAP_S
    if turn > now:
        time.sleep(turn - now)
    doc, _ = fetch_json(url, headers={'User-Agent': 'GameDeck/2.2', 'Accept': 'application/json'}, timeout=4, max_bytes=most)
    if not isinstance(doc, dict):
        raise ValueError('Steam gave no answer')   # « null » when it is asked too much: not a game it does not have
    return doc


def page(aid, language, cc):
    """Steam's page of ``aid``: {'ok', 'name', 'genres'} (its genres in ``language``), {'ok': False} when Steam has none."""
    doc = _get(PAGE + urllib.parse.urlencode({'appids': aid, 'l': language, 'cc': country(cc), 'filters': 'basic,genres,release_date'}))
    if str(aid) not in doc:
        raise ValueError('Steam did not answer for this number')
    v = doc[str(aid)]
    data = v.get('data') if isinstance(v, dict) and v.get('success') is True else None
    if not isinstance(data, dict) or not isinstance(data.get('name'), str) or not data['name'].strip():
        return {'ok': False}
    genres = [g.get('description').strip() for g in data.get('genres') or [] if isinstance(g, dict) and isinstance(g.get('description'), str) and g.get('description').strip()]
    out = data.get('release_date')   # « 9 juin 2021 », « Jun 9, 2021 »: only its year is read
    years = re.findall(r'(?<!\d)(?:19|20)\d\d(?!\d)', str(out.get('date') or '')) if isinstance(out, dict) and not out.get('coming_soon') else []
    return {'ok': True, 'name': data['name'].strip()[:200], 'genres': genres[:6], 'type': str(data.get('type') or ''), 'year': int(years[-1]) if years else 0}


def search(title, cc):
    """The numbers of Steam's search for ``title`` whose name is exactly the title, in Steam's order: its marks aside, else the
    collection it is sold in aside too (never another year's: « Resident Evil 2 » is not « Resident Evil 2 (1998) »)."""
    greek = with_greek(title)
    for asked in (title, greek) if greek else (title,):
        doc = _get(SEARCH + urllib.parse.urlencode({'term': str(asked)[:120], 'l': 'english', 'cc': country(cc)}), 512 * 1024)
        items = doc.get('items') if isinstance(doc, dict) else None
        found = [(int(x['id']), x['name']) for x in items or [] if isinstance(x, dict) and isinstance(x.get('id'), int) and x.get('type') in ('app', None)
                 and isinstance(x.get('name'), str)]
        exact = [n for n, name in found if plain(name) == plain(title)]
        exact = exact or [n for n, name in found if bare(name) == bare(title) and name_year(name) == name_year(title)]
        if exact:
            return exact[:3]
    return []


def decide(aid, title, language, cc, read_page=page, find=search, named=None, year=0, dated=None):
    """The game's Steam number today, its name and its genres: {'app', 'name', 'genres'} ('app' 0: Steam has no such game).
    ``named(aid)``: the names (``bare``) several releases of that number give. ``own``: Steam's name is exactly the title, or
    one of those names — a package's title then names one game of Steam's all the same. ``dated(aid)``: the year its releases
    give, 0 unknown: a game found by its name alone is of that year (an older game never takes its remake's number)."""
    def answer(app, p):
        own = bare(p['name']) == bare(title) or (named is not None and bare(p['name']) in named(app))
        return {'app': app, 'name': p['name'], 'genres': p.get('genres') or [], **({'own': True} if own else {})}
    none = {'app': 0, 'name': '', 'genres': []}
    if not aid:
        return _unnumbered(title, language, cc, read_page, find, year, answer) or none
    first = read_page(aid, language, cc)
    if first.get('ok'):
        got = answer(aid, first)
        if got.get('own') or same_game(title, first.get('name')):
            return got
    for other in find(title, cc) if str(title or '').strip() else []:
        if other == aid:
            continue
        p = read_page(other, language, cc)
        if p.get('ok') and same_game(title, p.get('name')) and (dated is None or not p.get('year') or not dated(aid) or _same_year(p, dated(aid))):
            return answer(other, p)
    return none


def _same_year(p, year):
    """Whether Steam's page ``p`` is of a game of ``year``, or of an older one sold again within a collection."""
    return abs((name_year(p['name']) or p.get('year') or 0) - year) <= 1 or sold_again(p['name'])


def _unnumbered(title, language, cc, read_page, find, year, answer):
    """The one game of Steam's that is the row without a number: see the module's notes. Steam may name its year (« Dead Space
    (2008) » beside its remake, « Dead Space »)."""
    if not bare(title) or not year:
        return None
    for asked in (title, f'{title} ({year})'):
        found = find(asked, cc)
        if len(found) != 1:
            continue
        p = read_page(found[0], language, cc)
        if not p.get('ok') or p.get('type') not in ('game', '', None) or bare(p['name']) != bare(title) or one_more(p['name']) != one_more(title):
            continue
        if _same_year(p, year):
            return answer(found[0], p)
    return None


def live_numbers(pairs, language='french', cc='', now=time.time, read_page=page, find=search, budget=CALL_S, named=None, dated=None):
    """``pairs``: [[steam number, catalogue title], …] → {"number": {'app', 'name', 'genres'}} for each one Steam answered for; a row
    without a number is [0, title, year] and answered under « 0|title|year » (a reading that failed, or that the time of the call did not allow, is left out and asked again later)."""
    out, wanted = {}, []
    lang = re.sub(r'[^a-z]', '', str(language or 'english').lower())[:24] or 'english'
    for pair in list(pairs or [])[:ASK_MOST]:
        try:
            aid, title = int(pair[0]), str(pair[1] or '')[:200]
            year = int(pair[2] or 0) if not aid and len(pair) > 2 else 0
        except (TypeError, ValueError, IndexError):
            continue
        if not 0 <= aid < 0x80000000 or not (aid or 1950 <= year <= 2100):
            continue
        key = (aid, plain(title) + (f"{'+' * one_more(title)} {year}" if year else ''), lang, country(cc))
        said = str(aid) if aid else f'0|{title}|{year}'
        with _lock:
            _read_file(now())
            hit = _cache.get(key)
        if hit and now() - hit[0] < (KEEP_S if hit[1] is not None else MISS_S):
            if hit[1] is not None:
                out[said] = hit[1]
        elif all(key != other[0] for other in wanted):
            wanted.append((key, title, said, year))
    if not wanted:
        return out
    until, failed, learnt, turn = time.monotonic() + budget, [0], [0], iter(wanted)

    def one(key, title, year):
        with _lock:
            other = _asking.get(key)
            if other is None:
                _asking[key] = threading.Event()
        if other is not None:   # another call is asking for it: its answer serves both
            other.wait(max(0.0, until - time.monotonic()))
            with _lock:
                hit = _cache.get(key)
            return hit[1] if hit else None
        value = None
        try:
            value = decide(key[0], title, lang, cc, read_page, find, named, year, dated)
            failed[0], learnt[0] = 0, learnt[0] + 1
        except Exception:  # noqa: BLE001 — Steam did not answer: nothing said, asked again later
            failed[0] += 1
        finally:
            _keep(key, now(), value)
            with _lock:
                done = _asking.pop(key, None)
            if done is not None:
                done.set()
        return value

    def work():
        while time.monotonic() < until and failed[0] < FAILURES:
            with _lock:
                following = next(turn, None)
            if following is None:
                return
            key, title, said, year = following
            value = one(key, title, year)
            if value is not None:
                out[said] = value
    together(work, min(AT_ONCE, len(wanted)), until)
    if learnt[0]:
        _write_file()
    return dict(out)
