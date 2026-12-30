"""The titles the search compares, kept in the catalogue's SQLite index.

The first search after a start — Steam's search suggestions, the panel's search — parsed the whole of catalog.json
to compare a few words with the title of every game and of its releases: 2.7 s of parsing, 5.7 s in all on the test
console (15 940 games), and 700 MB more in the backend for the next 90 s. The index now holds, for each game the
search looks at, its titles as they are compared; the search reads those, and reads in full only the few games it
answers with.

Same comparison as before, on the same strings: `compared` is what the search has always kept of a game, and the
ranking is `steam_native_match`'s own. An index without these titles, or with titles normalised by another version,
is not used: the whole catalogue is parsed as before.

A search of several words compared the letters of 34 500 titles and 148 000 names of releases
one by one: 2.8 to 5.4 s for « super mario sunshine » on a console, at each search, warm or not, and the merged store
gives a source 4 s. The titles are now also indexed by the start of their words (``word_index``, built once per catalogue
with the titles and kept with them): a search of several words only compares the games holding its words, about a thousand
(0.1 to 0.3 s); a search of one word, whose typos the likeness finds, still looks at every title.
The titles hold no Counter of their letters any more (127 MB and most of the load of 34 500
games — the bound counts them in the title itself), and a search of one word of five letters or more compares nothing under
the likeness its answer keeps (``above``): « prohibeast » 0.59 s, « castlevania » 0.44 s on the console.

A new search of one to five words still took 0.5 to 0.9 s on the console when its words
were short or common (« doom » 598 ms, « ori and the » 863 ms, « portal 2 » 476 ms, « final fantasy x » 504 ms): every title,
or every title holding one word of two, was compared letter by letter to keep the twelve most alike — most of them then
dropped as answers (``search_relevance.relevant`` keeps a title holding what was searched, or one at least 0.8 alike). A
search now compares only those: the titles holding what was searched, found in all the names at once (``names_index``: the
names joined in one text, searched by ``str.find``), and the titles whose names have a length that can be 0.8 alike
(``by_len``) — the same answer, from a few thousand names instead of 180 000. ``rarest``: the word of a search of three
words or more that the fewest titles hold — a title that lacks it is no answer (« kirby forgotten land » gave « The
Forgotten Land »).

A title written in another script than Latin. Titles were compared reduced to ASCII: « 导演模拟器 » reduced
to nothing and the game was never looked at, not even through the Latin titles of its releases; « 僕の6日間 »
reduced to « 6 » and was answered, at 0.94, to any search holding a 6. A title with no Latin word is now compared by
the letters of its own script; one written in two scripts keeps its Latin form and is found by the other too.
"""
import bisect
import hashlib
import json
import math
import threading
import time
from array import array
from collections import Counter, OrderedDict

from .catalog_common import normalize_title
from .title_scripts import foreign_key, foreign_letters
from .catalog_sqlite import MISS, INDEX_SCHEMA, IDLE_RELEASE_S, _SQLITE_ERROR, _dumps, file_key
from .catalog_steady import steady
from .runtime_metrics import count, span

# Titles whose compared form says which version of the comparison wrote the stored ones.
_PROBES = ('Pokémon Épée', 'N++', 'Final Fantasy VII', 'X-COM: Enforcer™', 'Part II', '導演模拟器 2', 'Straße', "Baldur's Gate 3", '东方光耀夜 ~ Lost Branch')
_NOTHING = {'matched': False, 'score': 0.0, 'method': 'none', 'game': None, 'suggestions': []}


def titles_revision():
    """What the stored titles depend on: how a game is reduced to what is compared. A version that reduces it
    otherwise does not read them."""
    probes = [compared({'title': title, 'sources': [{'title': title + ' v1.0', 'search_titles': [title]}]}) for title in _PROBES]
    return hashlib.sha256(json.dumps(probes + ['r1'], ensure_ascii=False).encode('utf-8','backslashreplace')).hexdigest()[:16]


def compared_form(title):
    """A title as it is compared: its normalised Latin form — or, when it has no Latin word, the letters of its own
    script (after the digits it may hold). '' for a title that says nothing."""
    latin = normalize_title(title)
    return foreign_key(title, latin) or latin


def held_by_title(needle, title):
    """Whether a title holds what is searched, as compared — in its Latin form or in the letters of its other
    script. Nothing is held by every title: a search with no letter at all holds nothing."""
    return bool(needle) and (needle in compared_form(title) or needle in foreign_letters(title))


def compared(game):
    """What the search compares of a game: its title, then those of its releases, each once, as `compared_form`
    gives them. A title written in two scripts is also compared by the letters of the other one. None for a game
    whose title says nothing."""
    title = game.get('title')
    hay = compared_form(title)
    if not hay:return None
    alts = []
    for src in game.get('sources') or []:
        titles = src.get('search_titles') if isinstance(src.get('search_titles'), list) else []
        for alt in [src.get('title'), src.get('release_title'), *titles]:
            a = compared_form(alt)
            if a:alts.append(a)
    foreign = foreign_letters(title)
    if foreign and foreign not in hay:alts.append(foreign)
    return [hay, *dict.fromkeys(alts)]


def _stored(game):
    if game.get('stale'):return None   # the search looks at the games that are shown
    titles = compared(game)
    return _dumps(titles) if titles else None


def write_titles(con, rows):
    """Called while the index is built, on its connection: the compared titles of each game, in the order of the games."""
    con.execute('create table titles(ord integer primary key, json text)')
    con.executemany('insert into titles values(?,?)', ((i, _stored(game)) for i, game in enumerate(rows)))
    con.execute('insert into meta values(?,?)', ('titles', titles_revision()))


def _entries(owner):
    """(key, entries) for the current catalogue — an entry is (ord, ord, title, None, [(release title, None)…]), the
    shape `build_match_index` gives with the game replaced by its ordinal and no count of letters — or MISS."""
    if not callable(getattr(owner, '_index_fresh', None)):return MISS
    key = owner._index_fresh()
    if not key:return MISS
    saved = getattr(owner, '_title_index', None)
    if saved and saved[0] == key:
        owner._title_index = (key, saved[1], time.monotonic())
        return key, saved[1]
    try:
        with owner._index_connect() as con:
            con.execute('BEGIN')
            meta = dict(con.execute("select key,value from meta where key in ('file_key','schema','titles')"))
            if meta.get('file_key') != key or meta.get('schema') != INDEX_SCHEMA:return MISS
            if meta.get('titles') != titles_revision():return MISS
            entries = []
            with span('catalog.title_index', memory=True):
                for ordinal, raw in con.execute('select ord, json from titles where json is not null order by ord'):
                    titles = json.loads(raw)
                    if not isinstance(titles, list) or not titles or not all(isinstance(t, str) and t for t in titles):raise ValueError('Invalid titles')
                    # No Counter of each title's letters (127 MB and most of the load for 34 500 games): the
                    # likeness's bound counts them in the title itself (steam_native_match._bound)
                    entries.append((ordinal, ordinal, titles[0], None, [(a, None) for a in titles[1:]]))
            if file_key(owner.store.path) != key:return MISS
        owner._title_index = (key, entries, time.monotonic())
        return key, entries
    except (ValueError, TypeError, OSError, _SQLITE_ERROR):
        count('catalog.title_index.fallback')
        return MISS


def release_idle_titles(owner, idle=None):
    """Called with the idle release of the parsed catalogue: the searches remembered are given back when nobody searched
    lately. The titles, their words' index and their names' index stay — they were given back
    too, and the first search after 90 s without one read 34 500 titles again and built both indexes: 440 to 834 ms on the
    console, against 32 ms for the next. They are what the search needs and nothing more (a few tens of MB for the whole
    Catalogue, built once per catalogue: a new catalogue's key replaces them); the parsed catalogue still goes."""
    saved = getattr(owner, '_title_index', None)
    limit = IDLE_RELEASE_S if idle is None else max(0.0, float(idle))
    if saved and time.monotonic() - saved[2] >= limit:
        owner._title_ranked = None


def word_key(word):
    """What a word is indexed by: its first three letters (a word searched is held by a title's word beginning with it),
    the whole of a shorter one (« 3 », « ii »)."""
    return word[:3]


def word_index(owner, entries):
    """For the titles' entries as `_entries` gives them: ({word key: positions in entries}, {compared title: first
    position}). Built once per list of entries (the list a catalogue patch carries over keeps it), kept beside it and
    released with it. A position counts once per key, whatever the number of its names holding it."""
    saved = getattr(owner, '_title_words', None)
    if saved and saved[0] is entries:
        return saved[1], saved[2]
    keys, exact = {}, {}
    with span('catalog.title_words'):
        for position, entry in enumerate(entries):
            hay, alts = entry[2], entry[4]
            exact.setdefault(hay, position)
            seen = set()
            for text in (hay, *(a for a, _c in alts)):
                for word in text.split():
                    key = word_key(word)
                    if key not in seen:
                        seen.add(key)
                        got = keys.get(key)
                        if got is None:
                            keys[key] = got = array('i')
                        got.append(position)
    _keep(owner, '_title_words', (entries, keys, exact))
    return keys, exact


def _keep(owner, name, value):
    try:
        setattr(owner, name, value)
    except (AttributeError, TypeError):
        pass   # an owner that keeps nothing (a double): computed again next time


def holding_positions(owner, entries, wanted, least):
    """The positions (in ``entries``) of the entries holding at least ``least`` of the words searched — a word of one of
    their names begins with it (for a number: is it, or begins with it): a superset of the titles `search_relevance` keeps."""
    keys, _exact = word_index(owner, entries)
    hits = Counter()
    asked = dict.fromkeys(word_key(w) for w in wanted)
    for key in asked:
        hits.update(keys.get(key, ()))
    least = max(1, min(int(least), len(asked)))   # two words of one start (« super superman ») are one key
    return [p for p, n in hits.items() if n >= least]


def holding(owner, entries, wanted, least):
    """The entries at ``holding_positions``."""
    return [entries[p] for p in holding_positions(owner, entries, wanted, least)]


def _holds_word(entry, word):
    """Whether a word of one of the entry's names begins with ``word`` (a number: is it)."""
    for text in (entry[2], *(a for a, _c in entry[4])):
        for have in text.split():
            if have == word or (not word.isdigit() and have.startswith(word)):
                return True
    return False


def rarest(owner, wanted):
    """The word of a search of three words or more held by the fewest titles of the Catalogue (a number apart; a
    word no title holds is a typo the likeness may find, not the rare one) — '' for fewer words or without the index."""
    if len(list(wanted or [])) < 3:
        return ''
    wanted = [w for w in dict.fromkeys(wanted) if w and not w.isdigit()]
    found = _entries(owner)
    if found is MISS:
        return ''
    _key, entries = found
    keys, _exact = word_index(owner, entries)
    counts = []
    for word in wanted:
        positions = keys.get(word_key(word), ())
        n = len(positions) if len(word) <= 3 else sum(1 for p in positions if _holds_word(entries[p], word))
        if n:
            counts.append((n, word))
    return min(counts)[1] if counts else ''


def names_index(owner, entries):
    """Every name of the entries (titles and releases') as one text per script — Latin names apart, so that one name
    in another script does not make the whole text four times its size — with where each name starts and whose it is, and
    the entries by the length of their names: ``([(text, starts, owners)…], {length: positions})``. Built once per list of
    entries, kept beside it and released with it."""
    saved = getattr(owner, '_title_names', None)
    if saved and saved[0] is entries:
        return saved[1], saved[2]
    parts = {True: ([], array('i'), array('i')), False: ([], array('i'), array('i'))}
    size = {True: 0, False: 0}
    by_len = {}
    # no span of its own: the registry of operations is bounded (built with the titles' first search)
    for position, entry in enumerate(entries):
        lengths = set()
        for text in (entry[2], *(a for a, _c in entry[4])):
            if not text or '\n' in text:
                continue
            latin = text.isascii()
            names, starts, owners = parts[latin]
            names.append(text)
            starts.append(size[latin] + 1)   # after the « \n » that opens each name
            owners.append(position)
            size[latin] += len(text) + 1
            lengths.add(len(text))
        for n in lengths:
            got = by_len.get(n)
            if got is None:
                by_len[n] = got = array('i')
            got.append(position)
    texts = [('\n' + '\n'.join(names) + '\n', starts, owners) for names, starts, owners in parts.values() if names]
    _keep(owner, '_title_names', (entries, texts, by_len))
    return texts, by_len


def holders(owner, entries, needle, most=6000):
    """The positions of the entries one of whose names holds ``needle`` (inside a word too), at most ``most``."""
    texts, _by_len = names_index(owner, entries)
    out = set()
    if not needle or '\n' in needle:
        return out
    for text, starts, owners in texts:
        at = text.find(needle)
        while at >= 0 and len(out) < most:
            name = bisect.bisect_right(starts, at) - 1
            if name >= 0:
                out.add(owners[name])
                # the next name: one title holding it many times is one position
                at = text.find(needle, (starts[name + 1] if name + 1 < len(starts) else len(text)))
            else:
                at = text.find(needle, at + 1)
    return out


def inside(owner, entries, needle):
    """The positions of the entries whose own title is a run of whole words of ``needle`` (five letters or more: the
    search holds that title, `steam_native_match._holds`, 0.94) — « Forgotten » for « kirby forgotten land »."""
    words = needle.split()
    if len(words) < 2:
        return set()
    _keys, exact = word_index(owner, entries)
    spans = {' '.join(words[i:j]) for i in range(len(words)) for j in range(i + 1, len(words) + 1)} - {needle}
    found = [span for span in spans if len(span) >= 5 and span in exact]
    if not found:
        return set()
    texts, _by_len = names_index(owner, entries)
    out = set()
    for span in found:   # every title of that text (``exact`` keeps the first)
        probe = '\n' + span + '\n'
        for text, starts, owners in texts:
            at = text.find(probe)
            while at >= 0:
                position = owners[bisect.bisect_right(starts, at + 1) - 1]
                if entries[position][2] == span:
                    out.add(position)
                at = text.find(probe, at + 1)
    return out


def likely_lengths(nlen, floor):
    """The lengths of a name that can be ``floor`` alike a text of ``nlen`` letters (2·min/(sum), the likeness's own bound)."""
    if floor <= 0 or nlen <= 0:
        return None
    lo = max(1, math.floor(nlen * floor / (2.0 - floor)) - 1)
    hi = math.ceil(nlen * (2.0 - floor) / floor) + 1
    return lo, hi


def exact_title(owner, title):
    """The game whose own title is compared as ``title`` (the first of the Catalogue's order), read in full; None."""
    found = _entries(owner)
    needle = compared_form(title)
    if found is MISS or not needle:
        return None
    key, entries = found
    position = word_index(owner, entries)[1].get(needle)
    if position is None:
        return None
    ordinal = entries[position][0]
    games = _games(owner, key, [ordinal])
    return None if games is MISS else games.get(ordinal)


_RANKED_KEPT = 32
_RANKED_LOCK = threading.Lock()


def _ranked(owner, key, entries, needle, k, strict, words=(), least=1, above=-1.0):
    """`rank` of the entries — of those holding ``least`` of ``words`` when two words or more are searched —, remembered
    for the same catalogue, title and words: Steam's suggestions and the merged store ask the same words again."""
    from .steam_native_match import rank
    words = tuple(words) if len(words) >= 2 else ()
    memo_key = (key, needle, k, bool(strict), words, int(least) if words else 0, float(above))
    with _RANKED_LOCK:   # searches run in worker threads (Steam's suggestions and the merged store at once)
        saved = getattr(owner, '_title_ranked', None)
        if not isinstance(saved, OrderedDict) or (saved and next(iter(saved))[0] != key):
            saved = OrderedDict()
            _keep(owner, '_title_ranked', saved)
        if memo_key in saved:
            saved.move_to_end(memo_key)
            return saved[memo_key]
    if above >= 0 and not strict:
        top = _search_rank(owner, entries, needle, k, words, least, above)
    elif words:
        top = rank(holding(owner, entries, words, least), needle, k, strict, above=above)
    else:
        # one word: every title is looked at (its typos, a word it is inside), first those holding the start of its longest
        # word (« witcher » of « the witcher »): the best of them leave the others to be passed over by their length
        first = rank(holding(owner, entries, [max(needle.split(), key=len)], 1), needle, k, strict, above=above)
        top = rank(entries, needle, k, strict, first, above)
    with _RANKED_LOCK:
        saved[memo_key] = top
        while len(saved) > _RANKED_KEPT:
            saved.popitem(last=False)
    return top


def _search_rank(owner, entries, needle, k, words, least, above):
    """A search's ``rank`` — of the titles holding what was searched (by their score, whatever it is) and of the
    titles that can be ``above`` alike it, the k best: what ``rank`` of every title gives once what the search drops
    (under ``above``, not holding it) is left out, without comparing the others."""
    from .steam_native_match import rank
    held = holders(owner, entries, needle)
    allowed = set(holding_positions(owner, entries, words, least)) if words else None
    first = rank([entries[p] for p in sorted(held)], needle, k, False)
    span_ = likely_lengths(len(needle), above)
    _texts, by_len = names_index(owner, entries)
    if span_ is None:
        rest = (p for p in range(len(entries)) if p not in held)
    else:
        rest = {p for n in range(span_[0], span_[1] + 1) for p in by_len.get(n, ()) if p not in held}
        rest |= inside(owner, entries, needle) - held   # a title the search holds, whatever its length
    if allowed is not None:
        rest = (p for p in rest if p in allowed)
    top = rank([entries[p] for p in sorted(rest)], needle, k, False, first, above)
    kept = {entries[p][0] for p in held}
    return [x for x in top if x[0] > above or x[2] in kept]   # ``rank`` fills a heap not yet full with any score


def _games(owner, key, ordinals):
    """The games at these ordinals, read in full and projected as the parsed catalogue holds them; MISS if it moved."""
    try:
        with owner._index_connect() as con:
            found = {}
            for ordinal in ordinals:
                row = con.execute('select json from games where ord=?', (ordinal,)).fetchone()
                game = json.loads(row[0]) if row else None
                if not isinstance(game, dict):return MISS
                found[ordinal] = owner._project_catalog_artwork(game)
        return found if file_key(owner.store.path) == key else MISS
    except (ValueError, TypeError, OSError, _SQLITE_ERROR):return MISS


def match_title(owner, title, limit=5, strict=False, words=(), least=1, above=-1.0):
    """`match_catalog`'s answer for a title among the games that are shown — from the titles of the index when it
    has them, else from the parsed catalogue as before. `strict`: for an adoption, see `steam_native_match.rank`.
    ``words`` (a search of several words): only the titles holding ``least`` of them are compared; ``above``: only
    the scores above it are wanted (the search's titles of one word of five letters or more: `search_relevance.LIKENESS`)."""
    from .steam_native_match import match_catalog
    answer = steady(owner, lambda: _match_indexed(owner, title, limit, strict, words, least, above))
    if answer is not MISS:return answer
    rows, index = owner.live_rows_and_index()
    return match_catalog(rows, title, 0, limit, index=index, strict=strict)


def _match_indexed(owner, title, limit, strict, words, least, above):
    from .steam_native_match import suggestion
    found = _entries(owner)
    if found is not MISS:
        needle = compared_form(title)
        if not needle:return dict(_NOTHING)
        key, entries = found
        top = _ranked(owner, key, entries, needle, max(1, int(limit or 5)), strict, words, least, above)
        if not top:return dict(_NOTHING)
        games = _games(owner, key, [i for _score, _minus, i in top])
        if games is not MISS:
            score, best = top[0][0], games[top[0][2]]
            return {'matched': score >= 0.84, 'recommended': score >= 0.92, 'score': round(float(score), 3), 'method': 'title',
                    'game': best if score >= 0.84 else None, 'suggestions': [suggestion(games[i], s) for s, _minus, i in top]}
    return MISS
