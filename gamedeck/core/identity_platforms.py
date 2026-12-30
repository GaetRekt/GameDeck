"""The consoles a game's identity is on, asked once of GameSourceHub (IGDB's own list as a last resort) and kept.

A catalogue row says its platforms as its source wrote them, the identity's mixed with the site's own tags: « windows »
on every release of a site, « PC » on every release of another (ankergames). Two rows of the console's catalogue showed what that hides:
- « Super Mario Galaxy [Recomp] (1.0.2) » says only « windows »; its identity, IGDB 1077, is a Wii and Wii U game
  (GameSourceHub's metadata, asked on the console);
- « Lost Odyssey » says « windows » and « Xbox 360 » like « A Knight's Quest », a PC game, says « windows » and its
  consoles; its identity, IGDB 7057, is an Xbox 360 game only, with no version for a PC. GameSourceHub's metadata says
  « windows » and « Xbox 360 » too (and « PC » for Bloodborne, a PlayStation 4 game): the sites' tags mixed in. IGDB's own
  list, asked by number with the user's keys, comes first.

``origin_platform`` reads what is kept here (``known``) and notes the identities it would like to know (``want``); the
plugin's calls that show games (a search, a page of the Catalogue, GameSourceHub's shelves) then ask for them in the
background (``ask_later``): IGDB by number for at most 8 identities when the user gave IGDB's keys, then at most one
request to GameSourceHub for the others (100 at most). Never during the call that shows the games: the next one
says the console. What is kept: the platform names, by identity, in ``identity-platforms.json`` beside the catalogue.
Nothing else, no title, no search.

- What an identity is (``kind``): IGDB's own type of the game (« DLC », « Expansion », « Pack »…), asked in the same question
  as its consoles (``game_type.type``), and for a Steam app by its number among IGDB's external games — the catalogue's
  releases say « full » of nearly everything (« Super Neptunia RPG: DLC Bundle » included): ``add_on`` reads this.
- Told when it arrives: each pass that learns something moves ``revision``; ``wait_change`` lets the interface wait for it
  (a search answers at once with what is known and the merged store is told by its event when a console arrives).

- A Steam app's kind by Steam itself: IGDB does not know every DLC of Steam (they stayed games for 30 days, the empty answer
  kept that long). Steam's store (IStoreBrowseService/GetItems, no key, 50 apps a question) says each app's type — 4 is a
  downloadable content — and an empty answer is asked again after a week (``NONE_S``), not a month.
- Adult content by the data (``adult``, ``adult_of``): Steam's content descriptors 3 « Adult Only Sexual Content » and 4
  « Frequent Nudity or Sexual Content » of the app, IGDB's theme « Erotic » of the identity — asked in the same questions.
  The Catalogue's rows carried neither (68 rows of 34 500 had themes, none a descriptor): the title alone decided.
"""
from __future__ import annotations

import re
import threading
import time

from .store import JsonStore

SCHEMA = 2            # 2: IGDB's own list first (the file of 1 held GameSourceHub's lists, sites' tags mixed in)
MOST = 20000          # identities kept
WANT_MOST = 500       # identities waiting to be asked
GSH_BATCH = 100
IGDB_MOST = 8         # IGDB questions in one pass
KEEP_S = 30 * 86400   # a known list is asked again after this long
NONE_S = 7 * 86400    # an identity nobody knew, after this long
WAITERS_MOST = 2      # Calls of wait_identity_platforms that may wait at once
PASS_S = 60.0         # one pass at most this often (GameSourceHub away: no request on every search)
_ALIAS = re.compile(r'^pc:(?:igdb:\d{1,10}|title:[a-z0-9]{6,64})$')
_KEY = re.compile(r'^pc:(?:igdb:\d{1,10}|title:[a-z0-9]{6,64}|steam:\d{1,10})$')   # A Steam app is kept for its kind only
# IGDB's types of a game that need another game to be played (game_types.type, casefolded): « DLC », « DLC / Addon »,
# « Expansion », « Pack / Addon » (« Super Neptunia RPG: DLC Bundle » on the console) — not « Standalone Expansion »
ADD_ON_TYPE = re.compile(r'^(?:dlc|pack|expansion)\b')
# IGDB's abbreviations (platforms.abbreviation) as the names GameSourceHub gives
IGDB_NAMES = {
    'pc': 'PC', 'linux': 'Linux', 'mac': 'Mac', 'x360': 'Xbox 360', 'xone': 'Xbox One', 'series x|s': 'Xbox Series X|S',
    'xbox': 'Xbox', 'wii': 'Wii', 'wiiu': 'Wii U', 'n64': 'Nintendo 64', 'ngc': 'Nintendo GameCube', 'nes': 'Nintendo Entertainment System',
    'snes': 'Super Nintendo Entertainment System', 'gb': 'Game Boy', 'gbc': 'Game Boy Color', 'gba': 'Game Boy Advance', 'nds': 'Nintendo DS',
    '3ds': 'Nintendo 3DS', 'switch': 'Nintendo Switch', 'switch 2': 'Nintendo Switch 2', 'ps1': 'PlayStation', 'ps2': 'PlayStation 2',
    'ps3': 'PlayStation 3', 'ps4': 'PlayStation 4', 'ps5': 'PlayStation 5', 'psp': 'PlayStation Portable', 'vita': 'PlayStation Vita',
    'dc': 'Dreamcast', 'saturn': 'Sega Saturn', 'genesis/megadrive': 'Sega Mega Drive/Genesis', 'sms': 'Sega Master System',
    'tg16': 'TurboGrafx-16/PC Engine', 'atari2600': 'Atari 2600',
}

_lock = threading.RLock()
_changed = threading.Condition(_lock)
_state = {'store': None, 'known': None, 'want': {}, 'busy': False, 'last': None, 'clock': time.time, 'forms': {}, 'asked': set(), 'igdb': None,
          'rev': 0}


def configure(path, clock=None):
    """The file kept beside the catalogue; None keeps it in memory only (tests, a backend without a settings folder)."""
    with _lock:
        _state['store'] = JsonStore(path, {'schema': SCHEMA, 'ids': {}}) if path else None
        _state['known'], _state['want'], _state['busy'], _state['last'] = None, {}, False, None
        _state['forms'], _state['asked'], _state['igdb'] = {}, set(), None
        _state['clock'] = clock or time.time
        _state['rev'], _state['written'] = 0, -1


def _kind(value) -> str:
    """A type of game as kept: IGDB's words casefolded (« dlc », « main game », « expansion »…), '' for none."""
    return re.sub(r'\s+', ' ', str(value or '')).strip().casefold()[:32]


def _clean(names):
    out = []
    for name in names if isinstance(names, list) else ():
        text = re.sub(r'\s+', ' ', str(name or '')).strip()[:48]
        if text and text not in out:
            out.append(text)
    return out[:24]


def _known():
    """Caller holds the lock. Read once. A file that is not JSON is an empty one (the store sets it aside); one that
    could not be read this time gives nothing and is asked again: `keep` does not write over it."""
    if _state['known'] is None:
        known = {}
        if _state['store'] is not None:
            try:
                document = _state['store'].load()
            except OSError:
                return {}
            rows = document.get('ids') if isinstance(document, dict) and document.get('schema') == SCHEMA else None
            for key, row in (rows.items() if isinstance(rows, dict) else ()):
                if isinstance(key, str) and _KEY.match(key) and isinstance(row, dict) and len(known) < MOST:
                    known[key] = {'p': _clean(row.get('p')), 't': float(row.get('t') or 0)}
                    if isinstance(row.get('k'), str):
                        known[key]['k'] = _kind(row['k'])
                    if isinstance(row.get('a'), bool):
                        known[key]['a'] = row['a']
        _state['known'] = known
    return _state['known']


def alias_of(game) -> str:
    """The identity a row is bound to (GameSourceHub's alias: pc:igdb:…, pc:title:…); '' for a Steam app or none."""
    from .gsh_metadata_batch import alias_for_entry
    try:
        alias = alias_for_entry(game) if isinstance(game, dict) else ''
    except Exception:
        alias = ''
    return alias if isinstance(alias, str) and _ALIAS.match(alias) else ''


def identity_key(row) -> str:
    """The identity two rows of the same game share — IGDB's or Steam's number; '' for none."""
    from .gsh_metadata_batch import alias_for_entry
    try:
        alias = alias_for_entry(row) if isinstance(row, dict) else ''
    except Exception:
        alias = ''
    return alias if isinstance(alias, str) and re.fullmatch(r'pc:(?:igdb|steam):\d{1,10}', alias) else ''


def one_per_identity(rows):
    """One row
    per identity and platform — the first, the best placed —, each row saying its identity (``identity``) so the store
    can do the same across pages. A port and the game with its emulator stay two (« Portage PC », charter § 15)."""
    seen, out = set(), []
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        key = row.get('identity') if isinstance(row.get('identity'), str) else identity_key(row)
        if key:
            row = {**row, 'identity': key}
            mark = (key, row.get('platform') or 'pc', row.get('platform_kind') or '')
            if mark in seen:
                continue
            seen.add(mark)
        out.append(row)
    return out


FORMS_MOST = 2000


def keep_form(alias, platform, kind):
    """The form (« port », « emulator ») a catalogue row of this identity was seen with on this console, in memory.
    A port wins over the game with its emulator: a card is the identity, and its catalogue may hold both."""
    if not alias or kind not in ('port', 'emulator'):
        return
    with _lock:
        forms = _state.setdefault('forms', {})
        key = (alias, platform)
        if forms.get(key) == 'port':
            return
        if key not in forms and len(forms) >= FORMS_MOST:
            del forms[next(iter(forms))]
        forms[key] = kind


def form_of(alias, platform) -> str:
    with _lock:
        return (_state.get('forms') or {}).get((alias, platform), '') if alias else ''


def known(alias):
    """The identity's platform names when they were asked; None when they were not (or not lately)."""
    if not alias:
        return None
    with _lock:
        row = _known().get(alias)
        if row is None:
            return None
        age = _state['clock']() - row['t']
        if age > (KEEP_S if row['p'] else NONE_S):
            return None
        return list(row['p'])


def kind_key(row) -> str:
    """The identity a row's kind is asked for — its GameSourceHub alias, else its Steam app (« pc:steam:N »); ''."""
    alias = alias_of(row) or identity_key(row)
    if alias:
        return alias
    try:
        number = int((row or {}).get('store_appid') or 0)
    except (TypeError, ValueError, AttributeError, OverflowError):
        number = 0
    return f'pc:steam:{number}' if 0 < number < 10 ** 10 else ''


def kind_of(key):
    """IGDB's type of the identity ('' when nobody knew it), None when it was not asked (or not lately)."""
    if not key:
        return None
    with _lock:
        row = _known().get(key)
        if row is None or 'k' not in row:
            return None
        if _state['clock']() - row['t'] > (KEEP_S if row['k'] else NONE_S):   # Nobody knew it, asked again after a week
            return None
        return row['k']


def adult_of(key):
    """Whether the identity or Steam app is adult content by its data (True/False), None when it was not asked."""
    if not key:
        return None
    with _lock:
        row = _known().get(key)
        if row is None or 'a' not in row or _state['clock']() - row['t'] > KEEP_S:
            return None
        return bool(row['a'])


def adult(row) -> bool:
    """A catalogue row is adult content by what Steam (its app's descriptors) or IGDB (its identity's themes) said; a
    row whose identity was never asked wishes it (asked in the background) and is not adult until then."""
    if not isinstance(row, dict):
        return False
    keys = []
    for key in (alias_of(row) or identity_key(row), kind_key(row)):
        if key and key not in keys:
            keys.append(key)
    try:
        number = int(row.get('store_appid') or 0)
    except (TypeError, ValueError, OverflowError):
        number = 0
    if 0 < number < 10 ** 10 and f'pc:steam:{number}' not in keys:
        keys.append(f'pc:steam:{number}')
    for key in keys:
        said = adult_of(key)
        if said:
            return True
        if said is None and key.startswith('pc:steam:'):
            want(key)
    return False


def is_add_on_kind(kind) -> bool:
    return bool(ADD_ON_TYPE.match(_kind(kind)))


def revision() -> int:
    """Moves each time something is learnt (a console, a kind)."""
    with _lock:
        return int(_state.get('rev') or 0)


def wait_change(since, timeout):
    """Wait at most ``timeout`` seconds for ``revision`` to move past ``since`` (a negative ``since``: say the
    current one at once). {'revision', 'changed', 'busy'}: the interface tells the merged store when a console arrives,
    and stops asking once nothing is being asked in the background."""
    try:
        since = int(since)
    except (TypeError, ValueError, OverflowError):
        since = -1
    try:
        timeout = max(0.0, min(30.0, float(timeout or 0)))
    except (TypeError, ValueError, OverflowError):
        timeout = 0.0
    if timeout != timeout:   # NaN
        timeout = 0.0
    end = time.monotonic() + timeout
    with _lock:
        while True:
            rev = int(_state.get('rev') or 0)
            if since < 0 or rev != since:
                return {'revision': rev, 'changed': since >= 0 and rev != since, 'busy': bool(_state['busy'] or _state['want'])}
            left = end - time.monotonic()
            if left <= 0 or not (_state['busy'] or _state['want']):
                return {'revision': rev, 'changed': False, 'busy': bool(_state['busy'] or _state['want'])}
            _changed.wait(left)


def pending(game) -> bool:
    """A row whose platform may still change — not a Steam app, bound to an identity whose
    consoles are not known yet (asked in the background): the merged store asks again a little later."""
    try:
        if int((game or {}).get('store_appid') or 0) > 0:
            return False
    except (TypeError, ValueError, AttributeError):
        pass
    alias = alias_of(game)
    return bool(alias) and known(alias) is None


def wait_for(app, since, timeout):
    """The RPC ``wait_identity_platforms`` — the background pass started if something is wished, then ``wait_change``
    (at most 30 s): the interface tells the merged store when a console or a kind arrives."""
    if app is None:
        return {'revision': -1, 'changed': False, 'busy': False}
    ask_later(app)
    # With GameSourceHub and IGDB out of reach a pass stays busy, and each call waited its 20 s in
    # one of the backend's threads — eight at a time could hold half of them. Two wait at most; the others are answered at
    # once (what is known now), and the interface asks again later as it does after any answer.
    with _lock:
        if _state.get('waiters', 0) >= WAITERS_MOST:
            return wait_change(since, 0)
        _state['waiters'] = _state.get('waiters', 0) + 1
    try:
        return wait_change(since, timeout)
    finally:
        with _lock:
            _state['waiters'] = max(0, _state.get('waiters', 0) - 1)


def want(alias):
    """Note an identity to ask in the background (the oldest wish goes first when too many wait)."""
    if not alias or not _KEY.match(alias):
        return
    with _lock:
        if alias in _state['want']:
            return
        if len(_state['want']) >= WANT_MOST:
            del _state['want'][next(iter(_state['want']))]
        _state['want'][alias] = True


def waiting():
    with _lock:
        return list(_state['want'])


def keep(found):
    """Keep what was learnt: {alias: [names]} ([] when nobody knew it), or {alias: {'p': names, 'k': kind}} (IGDB's
    type of the game too; 'p' None for a Steam app, whose consoles are Steam's). Returns how many were kept."""
    with _lock:
        rows, now, n = _known(), _state['clock'](), 0
        for alias, value in (found or {}).items():
            if not isinstance(alias, str) or not _KEY.match(alias):
                continue
            if alias not in rows and len(rows) >= MOST:
                del rows[next(iter(rows))]
            names = value.get('p') if isinstance(value, dict) else value
            row = {'p': _clean(names), 't': now}
            if isinstance(value, dict) and value.get('k') is not None:
                row['k'] = _kind(value.get('k'))
            elif 'k' in (rows.get(alias) or {}):
                row['k'] = rows[alias]['k']   # a pass that only learnt the consoles keeps what the kind was
            if isinstance(value, dict) and isinstance(value.get('a'), bool):
                row['a'] = value['a']
            elif 'a' in (rows.get(alias) or {}):
                row['a'] = rows[alias]['a']
            rows[alias] = row
            _state['want'].pop(alias, None)
            n += 1
        if n:
            _state['rev'] = int(_state.get('rev') or 0) + 1
            _changed.notify_all()
        store, rev, copy = _state['store'], _state['rev'], dict(rows) if n and _state['store'] is not None and _state['known'] is rows else None
    if copy is not None:
        _write(store, rev, copy)
    return n


_writing = threading.Lock()


def _write(store, rev, rows):
    """Writes the list outside the lock the searches and the Catalogue read (20 000 rows and two fsync held them back),
    one writer at a time; a list older than the one already written is not written."""
    with _writing:
        if _state.get('written', -1) >= rev or _state['store'] is not store:
            return
        try:
            store.save({'schema': SCHEMA, 'ids': rows})
            _state['written'] = rev
        except OSError:
            pass


def _from_gsh(app, ids, ask=None):
    """{alias: names} for what GameSourceHub's metadata knows of ``ids``; the ones it says it does not know: []."""
    if ask is None:
        from .gsh_discovery import query_discovery
        ask = query_discovery
    try:
        reply = ask(app, 'metadata', {'ids': list(ids)})
    except Exception:
        return {}
    if not isinstance(reply, dict) or not reply.get('ok'):
        return {}
    out = {}
    for row in reply.get('items') or []:
        if not isinstance(row, dict) or row.get('requested_id') not in ids:
            continue
        meta = row.get('metadata') if isinstance(row.get('metadata'), dict) else {}
        # Its type of the game when it gives IGDB's (« game_type »), '' when it does not: asked, nobody said
        out[row['requested_id']] = {'p': _clean(meta.get('platforms')), 'k': _kind(meta.get('game_type'))}
    for alias in reply.get('missing') or []:
        if alias in ids and alias not in out:
            out[alias] = {'p': [], 'k': ''}
    return out


def _from_igdb(app, alias):
    """IGDB's platforms for ``pc:igdb:N`` through the backend's own client (the user's keys); None when it cannot ask."""
    meta = getattr(app, 'external_meta', None)
    m = re.fullmatch(r'pc:igdb:(\d+)', alias or '')
    if not m or meta is None:
        return None
    try:
        if not (meta.enabled() and meta.igdb_configured()):
            return None
        rows = meta._igdb_id_query(int(m.group(1)))
    except Exception:
        return None
    if not isinstance(rows, list):
        return None
    if not rows:
        return []
    names = [IGDB_NAMES.get(str(p.get('abbreviation') or '').strip().casefold(), str(p.get('abbreviation') or ''))
             for p in rows[0].get('platforms') or [] if isinstance(p, dict)]
    return _clean(names)


def _pc_named(names) -> bool:
    return any(str(n or '').strip().lower() in {'pc', 'pc (microsoft windows)', 'windows', 'linux', 'mac', 'macos', 'dos'} for n in names or [])


IGDB_BATCH = 50       # identities in one IGDB question (« where id = (…) »)


def _from_igdb_many(app, aliases):
    """IGDB's platforms for several ``pc:igdb:N`` in one request through the backend's client (the user's keys, its pacing); {alias: names} ([] for a number IGDB does not know); None when it cannot ask."""
    meta = getattr(app, 'external_meta', None)
    numbers = [int(m.group(1)) for alias in aliases for m in [re.fullmatch(r'pc:igdb:(\d{1,10})', alias or '')] if m]
    if not numbers or meta is None:
        return None
    try:
        if not (meta.enabled() and meta.igdb_configured()):
            return None
        token = meta._igdb_token()
        rows = None
        # IGDB's type of the game in the same question; a service refusing the field is asked as before
        for fields in ('id,platforms.abbreviation,game_type.type,themes.name', 'id,platforms.abbreviation,game_type.type', 'id,platforms.abbreviation'):
            meta._pace('igdb', .27)
            try:
                rows = meta._igdb_request(f'where id = ({",".join(map(str, numbers))}); fields {fields}; limit {len(numbers)};', token=token)
            except Exception:
                rows = None
            if isinstance(rows, list):
                break
    except Exception:
        return None
    if not isinstance(rows, list):
        return None
    out = {f'pc:igdb:{n}': [] for n in numbers}
    for row in rows:
        if isinstance(row, dict) and f"pc:igdb:{row.get('id')}" in out:
            names = _clean([IGDB_NAMES.get(str(p.get('abbreviation') or '').strip().casefold(), str(p.get('abbreviation') or ''))
                            for p in row.get('platforms') or [] if isinstance(p, dict)])
            kind = _igdb_type(row)
            value = names if kind is None else {'p': names, 'k': kind}
            if isinstance(row.get('themes'), list):   # Asked with its themes — « Erotic » is adult content
                value = {'p': names, **({'k': kind} if kind is not None else {}), 'a': _erotic(row)}
            out[f"pc:igdb:{row.get('id')}"] = value
    return out


def _erotic(row) -> bool:
    return any(isinstance(t, dict) and str(t.get('name') or '').strip().casefold() in ('erotic', 'érotique') for t in row.get('themes') or [])


def _igdb_type(row):
    """IGDB's type of a game row (``game_type.type``), None when the row does not say it (the field was not asked)."""
    kind = row.get('game_type') if isinstance(row, dict) else None
    if isinstance(kind, dict):
        return _kind(kind.get('type'))
    return None


STEAM_SOURCE = 1   # IGDB's external_game_source of Steam


def _from_igdb_steam(app, keys):
    """IGDB's type of the games of these Steam apps (« pc:steam:N »), by their numbers among its external games, in
    one question; {key: {'p': [], 'k': kind}} ('' for a number IGDB does not know); None when it cannot ask."""
    meta = getattr(app, 'external_meta', None)
    numbers = [m.group(1) for key in keys for m in [re.fullmatch(r'pc:steam:(\d{1,10})', key or '')] if m]
    if not numbers or meta is None:
        return None
    try:
        if not (meta.enabled() and meta.igdb_configured()):
            return None
        token = meta._igdb_token()
        meta._pace('igdb', .27)
        uids = ','.join(f'"{n}"' for n in numbers)
        rows = meta._igdb_request(f'where external_games.uid = ({uids}) & external_games.external_game_source = {STEAM_SOURCE}; '
                                  f'fields id,game_type.type,themes.name,external_games.uid,external_games.external_game_source; limit {min(500, 4 * len(numbers))};',
                                  token=token)
    except Exception:
        return None
    if not isinstance(rows, list):
        return None
    out = {f'pc:steam:{n}': {'p': [], 'k': ''} for n in numbers}
    for row in rows:
        kind = _igdb_type(row) if isinstance(row, dict) else None
        if kind is None:
            continue
        for ext in row.get('external_games') or []:
            # the number of Steam itself, not another store's that happens to be the same digits
            if isinstance(ext, dict) and ext.get('external_game_source') == STEAM_SOURCE and f"pc:steam:{ext.get('uid')}" in out:
                key = f"pc:steam:{ext.get('uid')}"
                if not out[key]['k'] or is_add_on_kind(out[key]['k']) and not is_add_on_kind(kind):
                    out[key]['k'] = kind   # two IGDB games of one Steam app: the game wins over its add-on
                if _erotic(row):
                    out[key]['a'] = True
    return out


STEAM_ITEMS = 'https://api.steampowered.com/IStoreBrowseService/GetItems/v1/'
STEAM_DLC = 4                     # Steam's type of a downloadable content (EStoreAppType)
STEAM_ADULT = frozenset({3, 4})   # Steam's content descriptors: adult only sexual content, frequent nudity or sexual content


def _steam_items(numbers):
    """The answer of Steam's store for these apps (no key; 50 at most): its ``store_items``."""
    import json
    import urllib.parse
    from .secure_fetch import fetch_json
    query = {'ids': [{'appid': int(n)} for n in numbers], 'context': {'language': 'english', 'country_code': 'US'}}
    doc, _ = fetch_json(STEAM_ITEMS + '?' + urllib.parse.urlencode({'input_json': json.dumps(query, separators=(',', ':'))}),
                        headers={'Accept': 'application/json'}, timeout=12, max_bytes=2 * 1024 * 1024)
    return ((doc or {}).get('response') or {}).get('store_items') or []


def _from_steam_store(keys, ask=None):
    """Steam's own type (4: a downloadable content) and content descriptors of these Steam apps (« pc:steam:N »), in
    one question; {key: {'p': [], 'k': kind, 'a': adult}} ('' kind for an app Steam does not show); None when it cannot ask."""
    numbers = [int(m.group(1)) for key in keys for m in [re.fullmatch(r'pc:steam:(\d{1,10})', key or '')] if m][:50]
    if not numbers:
        return {}
    try:
        items = (ask or _steam_items)(numbers)
    except Exception:
        return None
    if not isinstance(items, list):
        return None
    out = {}
    for item in items:
        if not isinstance(item, dict):
            continue
        try:
            number = int(item.get('appid') or item.get('id') or 0)
        except (TypeError, ValueError, OverflowError):
            continue
        if number not in numbers:
            continue
        if item.get('success') not in (None, 1) or not item.get('visible', True) and not item.get('type'):
            out[f'pc:steam:{number}'] = {'p': [], 'k': '', 'a': False}
            continue
        kind = 'dlc' if item.get('type') == STEAM_DLC else ('main game' if item.get('type') == 0 else '')
        descriptors = {int(x) for x in item.get('content_descriptorids') or [] if isinstance(x, int) or str(x).isdigit()}
        out[f'pc:steam:{number}'] = {'p': [], 'k': kind, 'a': bool(descriptors & STEAM_ADULT)}
    return out


def ask_now(app, gsh=None, igdb=None, steam=None):
    """One pass: IGDB first, by number, for at most 8 identities (its own list of platforms: GameSourceHub's adds the
    sites' tags, « windows » for Lost Odyssey, « PC » for Bloodborne), then GameSourceHub for the rest. Without the
    user's IGDB keys, GameSourceHub alone. Returns how many were kept.

    The newest wishes first — the games of the search just made, not the hundred cards of the
    shelves asked before them; and while IGDB answers, an IGDB identity GameSourceHub gives with a PC among its platforms
    is not settled by it (the sites' « windows » would make Breath of the Wild a PC game): it waits for IGDB's next pass."""
    ids = list(reversed(waiting()))[:GSH_BATCH]
    if not ids:
        return 0
    with _lock:
        _state['asked'] = set(ids)
    found, asked, igdb_ok = {}, 0, _state.get('igdb')
    numbered = [alias for alias in ids if alias.startswith('pc:igdb:')][:IGDB_BATCH]
    if igdb is None and numbered and igdb_ok is not False:
        got = _from_igdb_many(app, numbered)   # One question for 50 identities (0.3 s), not 8 one by one
        igdb_ok = got is not None
        found.update(got or {})
        asked = IGDB_MOST   # the per-number questions below are for a client without the batch (tests)
    apps = [alias for alias in ids if alias.startswith('pc:steam:')][:IGDB_BATCH]
    if apps and igdb_ok is not False:
        got = _from_igdb_steam(app, apps)   # The kind of a Steam app, by its number among IGDB's external games
        if got is not None:
            igdb_ok = True if igdb_ok is None else igdb_ok
            found.update(got)
    if apps:
        # Steam's own type and descriptors of its apps — a DLC IGDB does not know, adult content by its descriptors
        store = _from_steam_store(apps, steam)
        for key, value in (store or {}).items():
            mine = found.get(key) if isinstance(found.get(key), dict) else {'p': []}
            kind = mine.get('k') or ''
            if value.get('k') == 'dlc' or not kind:
                kind = value.get('k') or kind   # Steam's word wins for its own DLC; IGDB's kind stays otherwise
            found[key] = {**mine, 'p': [], 'k': kind, 'a': bool(mine.get('a')) or bool(value.get('a'))}
    for alias in ids:
        if asked >= IGDB_MOST or not alias.startswith('pc:igdb:') or igdb_ok is False:
            continue
        got = (igdb or _from_igdb)(app, alias)
        if got is None:
            igdb_ok = False
            break   # no keys, IGDB away: not asked again in this pass
        igdb_ok = True
        asked += 1
        found[alias] = got
    with _lock:
        _state['igdb'] = igdb_ok
    rest = [alias for alias in ids if alias not in found]
    if rest:
        for alias, value in _from_gsh(app, rest, gsh).items():
            if alias not in rest:
                continue
            names = value.get('p') if isinstance(value, dict) else value
            if igdb_ok and alias.startswith('pc:igdb:') and (not names or _pc_named(names)):
                continue   # IGDB's own list will say it
            found[alias] = value
    # an identity nobody could answer stays wished for (GameSourceHub away, no IGDB keys): asked again on a later pass
    return keep(found)


PASSES_MOST = 16      # passes one background run makes while new identities are wished for (8 IGDB questions each)


def _fresh() -> bool:
    """Caller holds the lock: an identity is wished for that the last pass did not ask."""
    asked = _state.get('asked') or set()
    return any(alias not in asked for alias in _state['want'])


def ask_later(app, start=None):
    """Ask in a background thread what ``origin_platform`` wished to know; one pass at a time, never in the caller.

    A search after the shelves waited PASS_S (60 s) for its consoles — the shelves' pass had
    just run. PASS_S now only spaces the passes that would ask again what was already asked (GameSourceHub away); new
    identities are asked at once, and one run goes on while some are left (IGDB: 8 a pass)."""
    with _lock:
        now = _state['clock']()
        if _state['busy'] or not _state['want'] or app is None:
            return False
        if _state['last'] is not None and now - _state['last'] < PASS_S and not _fresh() and not _state.get('igdb'):
            return False
        _state['busy'], _state['last'] = True, now

    def run():
        try:
            for _ in range(PASSES_MOST):
                kept = ask_now(app)
                with _lock:
                    more = bool(_state['want']) and (_fresh() or (kept and _state.get('igdb')))
                if not more:
                    break
        except Exception:
            pass
        finally:
            with _lock:
                _state['busy'] = False
                _changed.notify_all()

    if start is not None:
        start(run)
        return True
    threading.Thread(target=run, name='gamedeck-identity-platforms', daemon=True).start()
    return True


def settle(aliases, timeout):
    """Wait at most ``timeout`` seconds for these identities to be known (the search's own rows); True when all are."""
    wanted = [a for a in aliases or [] if a]
    end = time.monotonic() + max(0.0, float(timeout or 0))
    with _lock:
        while True:
            if all(known(a) is not None for a in wanted):
                return True
            left = end - time.monotonic()
            if left <= 0 or not _state['busy']:
                return all(known(a) is not None for a in wanted)
            _changed.wait(left)
