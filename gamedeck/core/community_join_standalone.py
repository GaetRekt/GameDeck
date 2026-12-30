"""Public lists of the standalone clients, and their one-shot join ticket.

A standalone client takes the server as an argument: GameDeck writes neither its files nor Steam's launch options.
`join` only accepts an address the public list has just given for this content, and writes `<space>/join.json`
(0600, atomic). The shortcut's start program consumes it within 90 s (`community_standalone_start.ticket`).
"""
import html
import json
import re
import threading
import time

from . import community_standalone_job as job
from . import community_standalone_recipes as recipes
from .community_join import ADDRESS, SHOWN, address, clean
from .secure_fetch import fetch_json
from .user_io import safe_atomic_write
from .i18n import tr

DIRECTORIES = {'openra': ('https://master.openra.net/games?protocol=2&type=json', 60.0, 'master.openra.net'),
               'odamex': (None, 120.0, 'master1.odamex.net'),   # None: the Odamex master and its servers, by UDP
               'oldunreal': ('https://master.333networks.com/json/{game}?s=numplayers&o=d&r=1000', 450.0, '333networks')}
STRICT = {'oldunreal'}   # 333networks asks for one reading per 7.5 min at most, « Actualiser » included
TRUST, LISTED, PING_TTL = 600.0, 600, 120.0
_LOCK, _CACHE, _PINGS = threading.Lock(), {}, {}


def owns(service, pid):
    row = service.store.load().get(pid) if isinstance(pid, str) and re.fullmatch(r'community-[0-9a-f]{24}', pid) else None
    return isinstance(row, dict) and row.get('standalone') is True and row.get('launcher_id') in recipes.STANDALONE


def association(service, pid):
    """`(row, list source or '', recipe)` of a standalone association whose client is in place."""
    row = service.store.load().get(pid)
    recipe = recipes.content(row.get('content'))
    placed = job.present(job.space_of(service.app.dependencies.tools, pid), recipe)
    return row, recipe['directory'] if placed and recipe.get('directory') in DIRECTORIES else '', recipe


def _openra(raw, recipe):
    rows = []
    for item in (raw if isinstance(raw, list) else [])[:5000]:
        if not isinstance(item, dict) or item.get('mod') != recipe['mod'] or item.get('version') != recipe['version']:
            continue
        host, _, port = str(item.get('address') or '').rpartition(':')
        where = address(host, int(port)) if port.isdigit() else ''
        if not where:
            continue
        count = lambda key, top=64: item[key] if type(item.get(key)) is int and 0 <= item[key] <= top else 0
        state = item.get('state')
        reason = 'password' if item.get('protected') is True else 'account' if item.get('authentication') is True else 'started' if state != 1 else ''
        # The master sends names HTML-escaped (« &#039; »).
        rows.append({'address': where, 'name': clean(html.unescape(str(item.get('name') or '')), 80) or where, 'map': '', 'map_name': '', 'gametype': '',
                     'mode_name': clean(item.get('location'), 40), 'players': count('players'), 'max': count('maxplayers'),
                     'bots': count('bots'), 'hardcore': False, 'round': None, 'description': '',
                     'password': item.get('protected') is True, 'reason': reason, 'mode': '', 'after': 0})
    return rows


def _rows(client):
    return lambda raw, recipe: __import__('importlib').import_module('.community_standalone_' + client, __package__).rows(raw, recipe)


PARSERS = {'openra': _openra, 'odamex': _rows('odamex'), 'oldunreal': _rows('oldunreal')}


def directory(recipe, force=False, fetch=None, clock=time.monotonic):
    url, ttl, _ = DIRECTORIES[recipe['directory']]
    key = (recipe['directory'], recipe['key'])
    with _LOCK:
        cached = _CACHE.get(key)
        if cached and (not force or recipe['directory'] in STRICT) and clock() - cached[0] < ttl:
            return cached[1]
        if cached and force and clock() - cached[0] < min(ttl, 10.0):
            return cached[1]   # « Actualiser » pressed twice: one reading
    try:
        if url:
            raw, _ = (fetch or fetch_json)(url.format(game=recipe.get('lister', '')), headers={'Accept': 'application/json', 'User-Agent': 'GameDeck'}, timeout=20, max_bytes=8 * 1024 * 1024)
        else:
            from .community_standalone_odamex import read
            raw = (fetch or read)()
    except Exception:
        raise ValueError(tr('Liste publique du client injoignable pour le moment ; réessayer dans un instant.', 'Public list of the client unreachable for now; try again in a moment.')) from None
    rows = PARSERS[recipe['directory']](raw, recipe)
    with _LOCK:
        _CACHE[key] = (clock(), rows)
    return rows


def _cached(recipe, clock=time.monotonic):
    with _LOCK:
        cached = _CACHE.get((recipe['directory'], recipe['key']))
    return cached[1] if cached and clock() - cached[0] < TRUST else None


def servers(service, pid, force=False, clock=time.monotonic):
    _, source, recipe = association(service, pid)
    if not source:
        return {'ok': True, 'supported': False, 'reason': tr('Ce client n’a pas de liste publique que le Catalogue sait lire.', 'This client has no public list the Catalog can read.'), 'items': []}
    rows = [dict(row) for row in directory(recipe, force is True, clock=clock)]
    now = clock()
    for row in rows:
        row['compatible'] = not row['reason']
        row['full'] = bool(row['max']) and row['players'] + row['bots'] >= row['max']
        known = _PINGS.get(row['address'].rsplit(':', 1)[0])
        row['ping'] = known[1] if known and now - known[0] < PING_TTL else None
    rows.sort(key=lambda row: (not row['compatible'], row['full'], -row['players'], row['name'].lower()))
    return {'ok': True, 'supported': True, 'total': len(rows), 'items': [{**{k: row[k] for k in SHOWN}, 'why': row.get('why', '')} for row in rows[:LISTED]],
            'source': tr('Liste : ', 'List: ') + DIRECTORIES[source][2]}


def pings(service, pid, measure=None, clock=time.monotonic):
    from . import community_server_view as view
    _, source, recipe = association(service, pid)
    rows = (_cached(recipe, clock) or []) if source else []
    now = clock()
    hosts = list(dict.fromkeys(row['address'].rsplit(':', 1)[0] for row in sorted(rows, key=lambda r: (bool(r['reason']), -r['players']))
                               if not (_PINGS.get(row['address'].rsplit(':', 1)[0]) and now - _PINGS[row['address'].rsplit(':', 1)[0]][0] < PING_TTL)))[:view.PING_HOSTS]
    found = (measure or view.distances)(hosts) if hosts else {}
    for host in hosts:
        _PINGS[host] = (clock(), found.get(host))
    out = {row['address']: _PINGS[h][1] for row in rows for h in [row['address'].rsplit(':', 1)[0]] if _PINGS.get(h) and _PINGS[h][1] is not None}
    return {'ok': True, 'pings': out, 'measured': len(hosts)}


def pictures(service, pid, maps):
    return {'ok': True, 'images': {}}


def join(service, pid, account_id, where, player='', timer=None, clock=time.monotonic, now=time.time):
    if type(account_id) is not int or not 0 < account_id <= 0xffffffff:
        raise ValueError(tr('Compte Steam actif requis', 'Active Steam account required'))
    if not isinstance(where, str) or not ADDRESS.fullmatch(where):
        raise ValueError(tr('Adresse de serveur invalide', 'Invalid server address'))
    with service.lock:
        row, source, recipe = association(service, pid)
        app_id = (row.get('shortcuts') or {}).get(str(account_id))
        if type(app_id) is not int:
            raise ValueError(tr('Raccourci Steam absent : utiliser d’abord « Vérifier le raccourci ».', 'No Steam shortcut: first use “Check the shortcut”.'))
        known = next((item for item in (_cached(recipe, clock) or []) if item['address'] == where), None) if source else None
        # Never an address typed or supplied by a caller: only one the public list just gave for this content.
        if known is None:
            raise ValueError(tr('Serveur absent de la liste : l’actualiser, puis choisir de nouveau ce serveur.', 'Server missing from the list: refresh it, then choose the server again.'))
        if known['reason']:
            raise ValueError(tr('Ce serveur ne se rejoint pas d’ici (mot de passe, compte, ou partie commencée).', 'This server cannot be joined from here (password, account, or game started).'))
        space = job.space_of(service.app.dependencies.tools, pid)
        safe_atomic_write(space / 'join.json', json.dumps({'address': where, 'at': now()}).encode(), 0o600, ctx=service.app.user)
    return {'ok': True, 'pair_id': pid, 'app_id': app_id, 'mode': '', 'address': where, 'name': known['name']}


def find(service, where):
    """`(pid, '', row)` of the one standalone association whose list holds this address, else None."""
    pairs = []
    for pid in sorted(service.store.load()):
        try:
            if not owns(service, pid):
                continue
            _, source, recipe = association(service, pid)
            known = next((item for item in (_cached(recipe) or directory(recipe)) if item['address'] == where), None) if source else None
        except (ValueError, OSError, TypeError, KeyError):
            continue
        if known is not None:
            pairs.append((pid, '', dict(known)))
    return pairs[0] if len(pairs) == 1 else None
