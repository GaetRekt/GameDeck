"""Join a public Plutonium server from GameDeck: directory listing and a one-shot connect line.

Measured on a console. The launcher ignores any extra argument (the game is started
with its folder and session only), but the game executes its own config file when it starts: a
`connect <ip>:<port>` line there makes it join that server, and the game then rewrites the file
without the line. Verified for Modern Warfare 3 (iw5mp) and Black Ops II (t6mp, t6zm). World at War
and Black Ops solo/zombies clients (t4sp, t5sp) crash at start with such a line: for them the config
only sets a variable, run later by a file the game executes further into its start-up
(see community_join_hook).

Only an address read from the public directory moments ago is ever written, as `connect a.b.c.d:port`
followed by a GameDeck marker, so a stale line can be recognised and removed.
"""
import os
import re
import threading
import time
from pathlib import Path

from . import community_join_hook as hook
from . import community_server_view as view
from .secure_fetch import fetch_json
from .user_io import safe_atomic_write, safe_read_bytes
from .i18n import tr

DIRECTORY = 'https://plutonium.pw/api/servers'
# protocol key -> the game's config file inside the client folder. Verified keys only.
CONFIGS = {'iw5mp': 'storage/iw5/players/config_mp.cfg', 't6mp': 'storage/t6/players/plutonium_mp.cfg',
           't6zm': 'storage/t6/players/plutonium_zm.cfg', 't5sp': 'storage/t5/players/config.cfg',
           't4sp': 'storage/t4/players/profiles/*/config.cfg'}  # World at War keeps one config per profile.
MARK = b' //gamedeck-join'
STALE = re.compile(rb'^(?:connect \d{1,3}(?:\.\d{1,3}){3}:\d{2,5}|set gamedeck_join "set gamedeck_join set gamedeck_done 1; connect \d{1,3}(?:\.\d{1,3}){3}:\d{2,5}")'
                   rb' //gamedeck-join[ \t]*\r?\n?', re.M)
ADDRESS = re.compile(r'(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3}):(\d{2,5})')
TTL, TRUST, CLEANUP, MAX_CONFIG = 45.0, 600.0, 180.0, 1024 * 1024
LISTED, PING_TTL = 600, 120.0   # rows given to the screen, which filters and sorts them; how long a measured distance is kept
SHOWN = ('address', 'name', 'map', 'map_name', 'gametype', 'mode_name', 'players', 'max', 'bots', 'hardcore', 'round', 'description', 'password',
         'mode', 'compatible', 'full', 'reason', 'ping', 'after')   # `after`: 1 for a server that comes after its equals
_PINGS = {}   # host -> (when, milliseconds or None)
UNSUPPORTED = 'Rejoindre depuis le Catalogue n’est pas vérifié pour les modes installés de ce jeu. Passer par le navigateur de serveurs du jeu.'
def unsupported(): return tr(UNSUPPORTED, 'Joining from the Catalog is not verified for the installed modes of this game. Use the game’s server browser.')
_LOCK = threading.Lock()
_CACHE = {'at': 0.0, 'rows': None}
_WRITTEN = {'at': float('-inf')}  # When GameDeck last wrote a connect line: it is left alone until the game had time to read it.


def address(ip, port):
    """`a.b.c.d:port` for a public-looking IPv4 literal and a valid port, else ''."""
    match = ADDRESS.fullmatch(f'{ip}:{port}') if isinstance(ip, str) and type(port) is int else None
    if not match:
        return ''
    octets = [int(part) for part in match.groups()[:4]]
    if any(part > 255 for part in octets) or octets[0] in (0, 127) or not 0 < int(match.group(5)) <= 65535:
        return ''
    return match.group(0)


def clean(value, limit):
    """Server-supplied text without colour codes or control characters."""
    text = re.sub(r'\^[0-?]', '', value if isinstance(value, str) else '')   # ^0…^9 and the engine's further colours ^: ^; ^< ^= ^> ^?
    return ''.join(ch for ch in text if ch.isprintable()).strip()[:limit]


def normalise(raw):
    rows = []
    for item in (raw if isinstance(raw, list) else [])[:5000]:
        if not isinstance(item, dict) or item.get('game') not in CONFIGS:
            continue
        where = address(item.get('ip'), item.get('port'))
        players = item.get('players')
        if not where:
            continue
        game_map, gametype = clean(item.get('map'), 40), clean(item.get('gametype'), 24)
        rows.append({'address': where, 'game': item['game'], 'name': clean(item.get('hostname'), 80) or where,
                     'map': game_map, 'gametype': gametype,
                     'players': len(players) if isinstance(players, list) else 0,
                     'max': item['maxplayers'] if type(item.get('maxplayers')) is int and 0 < item['maxplayers'] <= 128 else 0,
                     'password': item.get('password') is True,
                     'revision': item['revision'] if type(item.get('revision')) is int else None,
                     # What the list shows beside the name — names for the engine's codes, and the rules the server gives.
                     'map_name': view.map_name(item['game'], game_map), 'mode_name': view.mode_name(item['game'], gametype),
                     'bots': item['bots'] if type(item.get('bots')) is int and 0 < item['bots'] <= 128 else 0,
                     'hardcore': item.get('hardcore') is True, 'round': view.round_of(item.get('codInfo')),
                     'description': clean(item.get('description'), 120), 'after': 0})
    return rows


def directory(force=False, fetch=fetch_json, clock=time.monotonic):
    with _LOCK:
        if _CACHE['rows'] is not None and not force and clock() - _CACHE['at'] < TTL:
            return _CACHE['rows']
    try:
        raw, _ = fetch(DIRECTORY, headers={'Accept': 'application/json', 'User-Agent': 'GameDeck'}, timeout=20, max_bytes=16 * 1024 * 1024)
    except Exception:
        # Said as what it is: without this the caller would report an invalid association.
        raise ValueError(tr('Liste publique du client injoignable pour le moment ; réessayer dans un instant.', 'Public list of the launcher unreachable for now; try again in a moment.')) from None
    rows = normalise(raw)
    with _LOCK:
        _CACHE.update(at=clock(), rows=rows)
    return rows


def _association(service, pid):
    if not isinstance(pid, str) or not re.fullmatch(r'community-[0-9a-f]{24}', pid):
        raise ValueError(tr('Association invalide', 'Invalid association'))
    row = service.store.load().get(pid)
    if not isinstance(row, dict) or row.get('launcher_id') != 'plutonium':
        raise ValueError(tr('Association Plutonium introuvable', 'Plutonium association not found'))
    _, selected = service.plutonium._base(row.get('game_id'))
    # protocol key -> launch mode id of this association, for the verified clients; and the base game's folder.
    return row, {mode['key']: mode['id'] for mode in selected['modes'] if mode['key'] in CONFIGS}, selected.get('install_root')


def _client(service):
    from .community_plutonium_service import workspace
    return Path(workspace(service.app.dependencies.tools)['client'])


def _revision(client):
    import json
    try:
        value = json.loads(safe_read_bytes(client / 'info.json', max_bytes=65536)).get('revision')
    except (OSError, ValueError, AttributeError):
        return None
    return value if type(value) is int else None


def _configs(client, relative):
    """Config files a pattern names: itself, or one per profile folder for World at War."""
    if '*' not in relative:
        return [client / relative]
    head, _, tail = relative.partition('/*/')
    try:
        return [client / head / name / tail for name in sorted(os.listdir(client / head))[:16] if not (client / head / name).is_symlink()]
    except OSError:
        return []


def _config(client, key):
    """The one config file the game will execute for this mode, or None."""
    found = [path for path in _configs(client, CONFIGS[key]) if not path.is_symlink() and path.is_file()]
    return found[0] if len(found) == 1 else None


def sweep(service):
    """Remove a GameDeck line the game never consumed, and GameDeck's loose config copies. Returns how many files changed."""
    cleaned = 0
    try:
        client = _client(service)
    except (ValueError, OSError):
        return 0
    cleaned += hook.remove(client, ctx=service.app.user)
    for path in [path for relative in sorted(set(CONFIGS.values())) for path in _configs(client, relative)]:
        try:
            if path.is_symlink() or not path.is_file():
                continue
            data = safe_read_bytes(path, ctx=service.app.user, max_bytes=MAX_CONFIG)
            fresh = STALE.sub(b'', data)
            if fresh != data:
                safe_atomic_write(path, fresh, path.stat().st_mode & 0o777, ctx=service.app.user)
                cleaned += 1
        except (OSError, ValueError):
            continue
    return cleaned


def _cb(service, pid):
    """The module that lists and joins for CB Launcher's games or a standalone client,
    when this association is one of them."""
    from . import community_join_cb, community_join_standalone
    return next((module for module in (community_join_cb, community_join_standalone) if module.owns(service, pid)), None)


def joinable(app, pid):
    """True when GameDeck can join this association's public servers: its launch then asks, even with one way to play.

    Modern Warfare 3 has a single mode and a menu that only answers a pointer: started directly, the player met
    that menu and never the server list. Local files only, no network."""
    from .community_access import service_for
    try:
        service = service_for(app)
        other = _cb(service, pid)
        return bool(other.association(service, pid)[1] if other else _association(service, pid)[1])
    except Exception:
        return False


def servers(service, pid, force=False, clock=time.monotonic):
    other = _cb(service, pid)
    if other:
        return other.servers(service, pid, force)
    _, keys, _ = _association(service, pid)
    if not keys:
        return {'ok': True, 'supported': False, 'reason': unsupported(), 'items': []}
    if time.monotonic() - _WRITTEN['at'] > CLEANUP:  # Refreshing the list while the game starts must not undo the join just requested.
        sweep(service)
    revision = _revision(_client(service))
    rows = [dict(row) for row in directory(force is True) if row['game'] in keys]
    now = clock()
    for row in rows:
        row['mode'] = keys[row['game']]
        # Why a server cannot be joined from here, when it cannot: the screen shows it with that reason, greyed.
        row['reason'] = 'password' if row['password'] else 'version' if revision is not None and row['revision'] not in (None, revision) else ''
        row['compatible'] = not row['reason']
        row['full'] = bool(row['max']) and row['players'] >= row['max']
        known = _PINGS.get(row['address'].rsplit(':', 1)[0])
        row['ping'] = known[1] if known and now - known[0] < PING_TTL else None
    # Servers one can enter now come first, the most populated on top; full ones stay listed after them.
    rows.sort(key=lambda row: (not row['compatible'], row['full'], -row['players'], row['name'].lower()))
    items = [{key: row[key] for key in SHOWN} for row in rows[:LISTED]]
    return {'ok': True, 'supported': True, 'revision': revision, 'total': len(rows), 'items': items}


def pings(service, pid, measure=None, clock=time.monotonic):
    """How far the servers of this association are, by address: one echo request to each host that has not been
    measured for two minutes — those with players first, two hundred at most. `None` for a host that did not answer."""
    other = _cb(service, pid)
    if other:
        return other.pings(service, pid)
    _, keys, _ = _association(service, pid)
    with _LOCK:
        rows = [row for row in (_CACHE['rows'] or []) if row['game'] in keys]
    now = clock()
    hosts = []
    for row in sorted(rows, key=lambda row: (row['password'], -row['players'])):
        host = row['address'].rsplit(':', 1)[0]
        known = _PINGS.get(host)
        if host not in hosts and not (known and now - known[0] < PING_TTL):
            hosts.append(host)
    hosts = hosts[:view.PING_HOSTS]
    if hosts:
        found = (measure or view.distances)(hosts)
        now = clock()
        for host in hosts:
            _PINGS[host] = (now, found.get(host))
        for host in [host for host, (when, _ms) in list(_PINGS.items()) if now - when > 10 * PING_TTL]:
            _PINGS.pop(host, None)
    out = {}
    for row in rows:
        known = _PINGS.get(row['address'].rsplit(':', 1)[0])
        if known and known[1] is not None and now - known[0] < PING_TTL:
            out[row['address']] = known[1]
    return {'ok': True, 'pings': out, 'measured': len(hosts)}


def pictures(service, pid, maps):
    """The pictures the base game ships for maps of this association's list, twelve at most a call."""
    from . import community_map_image
    other = _cb(service, pid)
    if other:
        return other.pictures(service, pid, maps)
    _, keys, root = _association(service, pid)
    wanted = [name for name in (maps if isinstance(maps, list) else [])[:48] if isinstance(name, str)]
    with _LOCK:
        client = {}
        for row in _CACHE['rows'] or []:
            if row['game'] in keys:
                client.setdefault(row['map'], row['game'])
    # Only a map the public directory just listed for this game is looked for, under the name its client gives it.
    return {'ok': True, 'images': community_map_image.pictures(root, [(client[name], name) for name in dict.fromkeys(wanted) if name in client])}


def join(service, pid, account_id, where, player='', clock=time.monotonic, timer=threading.Timer):
    other = _cb(service, pid)
    if other:
        from .community_cb_window import forget
        try:
            if other.__name__.endswith('_cb'):
                forget(service, pid)     # what an earlier version may have left in the launcher's settings
        except (OSError, ValueError, RecursionError):
            pass
        return other.join(service, pid, account_id, where, player, timer=timer)
    if type(account_id) is not int or not 0 < account_id <= 0xffffffff:
        raise ValueError(tr('Compte Steam actif requis', 'Active Steam account required'))
    if not isinstance(where, str) or not ADDRESS.fullmatch(where):
        raise ValueError(tr('Adresse de serveur invalide', 'Invalid server address'))
    with service.lock:
        row, keys, root = _association(service, pid)
        if not keys:
            raise ValueError(unsupported())
        app_id = (row.get('shortcuts') or {}).get(str(account_id))
        if type(app_id) is not int:
            raise ValueError(tr('Raccourci Steam absent : utiliser d’abord « Vérifier le raccourci ».', 'No Steam shortcut: first use “Check the shortcut”.'))
        with _LOCK:
            fresh = _CACHE['rows'] is not None and clock() - _CACHE['at'] < TRUST
            known = next((item for item in (_CACHE['rows'] or []) if item['address'] == where and item['game'] in keys), None) if fresh else None
        # Never an address typed or supplied by a caller: only one the public directory just listed for this game.
        if known is None:
            raise ValueError(tr('Serveur absent de la liste : l’actualiser, puis choisir de nouveau ce serveur.', 'Server missing from the list: refresh it, then choose the server again.'))
        if known['password']:
            raise ValueError(tr('Ce serveur demande un mot de passe : le rejoindre depuis le jeu.', 'This server asks for a password: join it from the game.'))
        client = _client(service)
        path = _config(client, known['game'])
        if path is None:
            raise ValueError(tr('Lancer une première fois ce mode du jeu avant de rejoindre un serveur depuis le Catalogue.', 'Launch this mode of the game once before joining a server from the Catalog.'))
        sweep(service)
        data = safe_read_bytes(path, ctx=service.app.user, max_bytes=MAX_CONFIG)
        hooked = known['game'] in hook.HOOKS
        if hooked:  # These clients crash on a start-up `connect`: a file they execute later runs it instead.
            hook.install(client, known['game'], root, data, ctx=service.app.user)
        line = (hook.line(where) if hooked else b'connect ' + where.encode('ascii')) + MARK + b'\n'
        safe_atomic_write(path, data + (b'' if data.endswith(b'\n') or not data else b'\n') + line, path.stat().st_mode & 0o777, ctx=service.app.user)
        _WRITTEN['at'] = time.monotonic()
        with service.store.lock:
            state = service.store.load()
            if isinstance(state.get(pid), dict):
                state[pid]['last_join'] = {'address': where, 'name': known['name'], 'map': known['map'], 'gametype': known['gametype'],
                                           'mode': keys[known['game']], 'players': known['players'], 'max': known['max'], 'at': int(time.time())}
                service.store.save(state)
    # The game removes the line itself when it starts; if it never starts, GameDeck does.
    pending = timer(CLEANUP, sweep, args=(service,))
    pending.daemon = True
    pending.start()
    return {'ok': True, 'pair_id': pid, 'app_id': app_id, 'mode': keys[known['game']], 'address': where, 'name': known['name']}
