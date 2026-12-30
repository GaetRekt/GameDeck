"""Public servers of the games CB Launcher brings — Call of Duty 2 (CoD2x), Call of Duty 4 (CoD4X) and Modern Warfare 2
(IW4x): listed from the games' own master servers, joined through the launcher's « Launch Options ».

The list of servers for the other launchers, where it can be done. Measured on a
console (launcher 3.6.2, CoD4X 21.8, CoD2x 1.4.6.8):

- the launcher publishes no directory, but the games' master servers still answer the engine's own query: one
  `getservers` to the master gives the addresses (about 1 180 for Call of Duty 4, 400 for Call of Duty 2), one `getinfo`
  to each server gives its name, map, mode, players and password, and the round trip of that answer is its distance;
- a `connect` line in the game's config is refused (« Unknown command "connect" », the config is read before the
  command exists), a delay before it changes nothing, and the file the game executes later comes from its archive;
- the launcher keeps, per game, a « Launch Options » setting it hands to the game: with `+connect <address>` there,
  « Multijoueur » lands in the server (choice of the team on a public server, one minute after the press).

So GameDeck writes that setting in the association's own launcher folder, with the time, and removes it when it is
older than a launch takes: the launcher does not consume it, and a later « Multijoueur » must open the menu again.
Only an address the masters listed moments ago is ever written. A Call of Duty 2 server that checks the game's key
with the publisher may still refuse the copy (« Key Code in use »): nothing in what it says of itself tells it apart.

A server that says it holds more players than the game allows (111 of 231 on the first line of a list read)
answers the question but never a connection: the game waited on « Awaiting challenge… » for a minute. Such a server
is listed as one that cannot be joined.

Call of Duty 4 has two kinds of servers on the same master: CoD4X ones (their version reads « x21 », 719 of 919 in
a list read), which the launcher's client enters, and servers of the original game, which ask the publisher whether the
game's key is in use — the first one tried answered « Key Code in use ». Those stay joinable (some do not ask), but
they come after the CoD4X ones and say so.

Modern Warfare 2 (IW4x r5318). Its list is a web page of the
client's project (`master.iw4x.io`, some 230 servers), each server then answering `getinfo` like the others;
« clients » are people there, « bots » beside. A `+connect` in the launch options leaves the game at its menu: the
client reads the address as `iw4x://<address>` (its own source says so) and connects once started. The first server
makes the game compute a « security level » for three minutes, once. A game that still has the name the client
gives everyone, « Unknown Soldier », is sent away by the servers' guards (« Your name is not allowed on this
server »): while the game's own file holds that name, the option also carries `+set name <word>`, the word made of
the name Steam shows. The launcher drops quotes, so the name is one word and the address comes first.
"""
import json
import re
import select
import socket
import threading
import time
import unicodedata
from pathlib import Path

from . import community_join as cj
from . import community_server_view as view
from .secure_fetch import fetch_json
from .user_io import safe_atomic_write, safe_read_bytes
from .i18n import tr

# launcher's key of the game -> its masters (host, port), the protocol its servers speak, the mode GameDeck starts,
# the most players a server of the game holds, and how the servers that never ask the publisher about the game's key
# name their version (CoD4X: « x21 »; nothing tells them apart for Call of Duty 2).
CONNECT = '+set gamedeck_join {at} +connect {where}'
# `costs`: what puts a server after its equals in the list — it may refuse the game's key (`unsure`), it makes the game
# download a mod first (`modded`), or it does not say what the others say (`unsaid`: for Call of Duty 2, the servers
# that name themselves « cracked » take any copy — two of two entered on a console — and
# nearly every peopled server is a modified one, so a mod is no reason to come later there).
GAMES = {'cod4x': {'masters': (('cod4master.activision.com', 20810),), 'protocol': 6, 'mode': 'multiplayer', 'players': 64, 'keyless': 'x', 'option': CONNECT,
                   'costs': ('unsure', 'modded')},
         'cod2x': {'masters': (('cod2master.activision.com', 20710), ('master.cod2x.me', 20710)), 'protocol': 118, 'mode': 'multiplayer', 'players': 64, 'keyless': '', 'option': CONNECT,
                   'says': 'crack', 'costs': ('unsaid',)},
         # Modern Warfare 2 (IW4x): its list is a web page of the client's project, asked for one protocol; the servers
         # then answer the same `getinfo` as the others. The client takes the address as `iw4x://…` (a `+connect` leaves
         # it at its menu), and keeps the player's name in a file of the game's folder.
         'iw4x': {'masters': (), 'listing': 'https://master.iw4x.io/v1/servers/iw4x?protocol=%d', 'protocol': 153, 'mode': 'multiplayer', 'players': 64, 'keyless': '',
                  'option': 'iw4x://{where} +set gamedeck_join {at}', 'config': 'players/iw4x_config.cfg', 'unnamed': 'unknown soldier', 'costs': ('modded',)}}
KEY = 'serveur d’origine : peut refuser la clé du jeu'
def _key(): return tr(KEY, 'original server: may refuse the game’s key')
# What the screen says once above the list of a game.
NOTES = {'iw4x': 'Au premier serveur, le jeu calcule son « niveau de sécurité » : deux à trois minutes d’attente, une seule fois. Tant que le nom dans le jeu est « Unknown Soldier », que les serveurs renvoient, GameDeck lui donne le nom Steam du compte.',
         'cod4x': 'Un serveur d’origine peut refuser la clé du jeu (« Key Code in use ») : les serveurs CoD4X, en tête, ne la demandent pas.',
         'cod2x': 'Beaucoup de serveurs vérifient la clé du jeu et refusent une copie dont la clé est déjà utilisée (« Key Code in use ») : en essayer un autre. Ceux qui s’annoncent « cracked » ne la vérifient pas : ils sont en tête.'}
NOTES_EN = {'iw4x': 'At the first server, the game computes its “security level”: two to three minutes of waiting, only once. As long as your in-game name is “Unknown Soldier”, which servers send back, GameDeck gives it your Steam name.',
            'cod4x': 'An original server may refuse the game’s key (“Key Code in use”): CoD4X servers, listed first, do not ask for it.',
            'cod2x': 'Many servers check the game’s key and refuse a copy whose key is already in use (“Key Code in use”): try another one. Those that announce themselves as “cracked” do not check it: they are listed first.'}
TTL, EXPIRY, BUDGET, MAX_SERVERS, MAX_PROPERTIES = 120.0, 45, 4.0, 2000, 128 * 1024
_WHERE = r'\d{1,3}(?:\.\d{1,3}){3}:\d{2,5}'
OURS = re.compile(r'(?:^| )(?:\+set gamedeck_join (\d{1,12}) \+connect ' + _WHERE + r'|iw4x://' + _WHERE + r' \+set gamedeck_join (\d{1,12})(?: \+set name [A-Za-z0-9_.-]{3,15})?)$')
NAMED = re.compile(rb'^seta name "([^"\r\n]{0,64})"[ \t]*\r?$', re.M)
MAX_CONFIG = 1024 * 1024
SOURCE = 'Liste publique du jeu'
_LOCK = threading.Lock()
_CACHE = {}   # game key -> (when, rows)


def addresses(body):
    """The addresses of one master answer: after the first backslash, seven bytes each — a backslash, four of address,
    two of port — until « EOT ». An address may itself hold a backslash, so nothing is split on it."""
    found, at = [], body.find(b'\\')
    while 0 <= at and at + 7 <= len(body) and body[at:at + 1] == b'\\':
        record = body[at + 1:at + 7]
        if record[:3] in (b'EOT', b'EOF'):
            break
        where = cj.address('%d.%d.%d.%d' % tuple(record[:4]), record[4] << 8 | record[5])
        if where:
            found.append(where)
        at += 7
    return found


def info(data):
    """What a server says of itself in an `infoResponse`: `{key: value}`, or None for anything else."""
    head, _, body = data.partition(b'\n')
    if head != b'\xff\xff\xff\xffinfoResponse' or len(body) > 2048:
        return None
    try:
        text = body.decode('utf-8')      # a few servers write their name in UTF-8 (« Serveur FR privé »)
    except UnicodeDecodeError:
        text = body.decode('latin-1')    # most in the engine's own one byte a letter
    parts = text.split('\\')[1:]
    return dict(zip(parts[0::2], parts[1::2]))


def listed_by(url, fetch=fetch_json):
    """The addresses a web list gives (`{"servers": [{"ip": …, "port": …}, …]}`), in its order; [] when it cannot be read."""
    try:
        raw, _ = fetch(url, headers={'Accept': 'application/json', 'User-Agent': 'GameDeck'}, timeout=12, max_bytes=4 * 1024 * 1024)
    except Exception:
        return []
    rows = raw.get('servers') if isinstance(raw, dict) else None
    found = (cj.address(row.get('ip'), row.get('port')) for row in (rows if isinstance(rows, list) else [])[:MAX_SERVERS] if isinstance(row, dict))
    return list(dict.fromkeys(where for where in found if where))


def ask(masters, protocol, open_socket=None, resolve=socket.gethostbyname, clock=time.monotonic, budget=BUDGET, wait=select.select, known=()):
    """`{address: (what the server says, milliseconds)}` for the servers the masters list — and those of `known`, the
    addresses a web list gave — that answered in time.
    One query to each master, one to each server, on one socket; an answer counts when it comes from an address
    that was asked and carries the word sent with the question."""
    try:
        sock = (open_socket or (lambda: socket.socket(socket.AF_INET, socket.SOCK_DGRAM)))()
    except OSError:
        return {}
    word, end = b'gd%06d' % (int(clock() * 1000) % 1000000), clock() + budget
    listed, sent, found = {}, {}, {}
    try:
        sock.setblocking(False)
        asked = set()
        for host, port in masters:
            try:
                target = (resolve(host), port)
                sock.sendto(b'\xff\xff\xff\xffgetservers %d full empty' % protocol, target)
                asked.add(target)
            except OSError:
                continue
        quiet = clock() + 1.5      # a master sends its list in several packets; the last one is not announced
        while asked and clock() < min(quiet, end):
            ready, _, _ = wait([sock], [], [], max(0.0, min(quiet, end) - clock()))
            if not ready:
                break
            try:
                data, source = sock.recvfrom(65535)
            except OSError:
                continue
            if source in asked and data.startswith(b'\xff\xff\xff\xffgetserversResponse'):
                for where in addresses(data[22:]):
                    if len(listed) < MAX_SERVERS:
                        listed.setdefault(where)
                quiet = clock() + 0.6
        for where in known:
            if len(listed) < MAX_SERVERS:
                listed.setdefault(where)
        pending = list(reversed(listed))
        idle = clock() + 1.2
        while clock() < end and (pending or (len(found) < len(sent) and clock() < idle)):
            for _ in range(15):          # fifteen questions, then whatever has come back: no burst of a thousand packets
                if not pending:
                    break
                where = pending.pop()
                host, _, port = where.rpartition(':')
                try:
                    sock.sendto(b'\xff\xff\xff\xffgetinfo ' + word, (host, int(port)))
                    sent[(host, int(port))] = (where, clock())
                    idle = clock() + 1.2
                except OSError:
                    continue
            ready, _, _ = wait([sock], [], [], 0.005)
            while ready:
                try:
                    data, source = sock.recvfrom(4096)
                except OSError:
                    break
                said = info(data) if source[:2] in sent else None
                where, when = sent.get(source[:2], ('', 0.0))
                if said is not None and where not in found and said.get('challenge') == word.decode('ascii'):
                    found[where] = (said, max(1, min(999, round((clock() - when) * 1000))))
                ready, _, _ = wait([sock], [], [], 0)
    finally:
        sock.close()
    return found


def _count(value, limit):
    return int(value) if isinstance(value, str) and value.isdigit() and int(value) <= limit else 0


def normalise(key, found):
    """The rows of the list, in the shape the launcher's directory gives them (see community_join.normalise)."""
    rows = []
    for where, (said, ms) in found.items():
        clients, humans = _count(said.get('clients'), 128), said.get('g_humanplayers')
        players = min(clients, _count(humans, 128)) if isinstance(humans, str) and humans.isdigit() else clients   # CoD4X counts people apart from bots
        bots = _count(said.get('bots'), 128) if 'bots' in said else clients - players   # IW4x: « clients » are people, « bots » beside them
        game_map, gametype = cj.clean(said.get('mapname'), 40), cj.clean(said.get('gametype'), 24)
        modded = said.get('mod') == '1' or bool(said.get('fs_game'))    # IW4x names the mod's folder in `fs_game`
        mod = cj.clean(str(said.get('game') or said.get('fs_game') or '').rsplit('/', 1)[-1], 40) if modded else ''
        note = ('Mod : ' + mod) if mod else tr('Serveur modifié', 'Modded server') if modded else ''
        unsure = not str(said.get('shortversion') or '').startswith(GAMES[key]['keyless'])   # '' for a game where nothing tells: none is unsure
        name = cj.clean(said.get('hostname'), 80) or where
        rows.append({'address': where, 'game': key, 'name': name, 'map': game_map, 'gametype': gametype,
                     'players': players, 'max': _count(said.get('sv_maxclients'), 128),
                     'password': said.get('pswrd') == '1' or said.get('isPrivate') == '1', 'revision': _count(said.get('protocol'), 9999) or None,
                     'map_name': view.map_name(key, game_map), 'mode_name': view.mode_name(key, gametype),
                     'bots': bots, 'hardcore': said.get('hc') == '1', 'round': 0,
                     'over': max(_count(said.get('clients'), 99999) + (bots if 'bots' in said else 0), _count(said.get('sv_maxclients'), 99999)) > GAMES[key]['players'],
                     'unsure': unsure, 'modded': modded, 'unsaid': bool(GAMES[key].get('says')) and GAMES[key]['says'] not in name.lower(), 'description': (note + ' · ' + _key() if note else _key()[0].upper() + _key()[1:]) if unsure else note, 'ms': ms})
    return rows


def directory(key, force=False, query=ask, clock=time.monotonic, web=listed_by):
    with _LOCK:
        known = _CACHE.get(key)
        if known and not force and clock() - known[0] < TTL:
            return known[1]
    game = GAMES[key]
    if game.get('listing'):   # a web list names the servers; each one is then asked like the others
        listed = web(game['listing'] % game['protocol'])
        found = query(game['masters'], game['protocol'], known=listed) if listed else {}
    else:
        found = query(game['masters'], game['protocol'])
    rows = normalise(key, found)
    if not rows:   # said as what it is; an older list is not shown as the present one
        raise ValueError(tr('Liste publique du jeu injoignable pour le moment ; réessayer dans un instant.', 'Public list of the game unreachable for now; try again in a moment.'))
    with _LOCK:
        _CACHE[key] = (clock(), rows)
    return rows


def owns(service, pid):
    """True when this association is one of CB Launcher's."""
    row = service.store.load().get(pid) if isinstance(pid, str) and re.fullmatch(r'community-[0-9a-f]{24}', pid) else None
    return isinstance(row, dict) and row.get('launcher_id') == 'cb-launcher'


def association(service, pid):
    """`(row, game key or '', the base game's plan)` of a CB Launcher association whose game is still the one associated."""
    row = service.store.load().get(pid)
    _, _, selected = service.cb._base(row.get('game_id'))
    key = selected.get('property_key')
    modes = (row.get('launch_modes') or {}).get('modes') if isinstance(row.get('launch_modes'), dict) else None
    ready = key in GAMES and isinstance(modes, list) and any(isinstance(m, dict) and m.get('id') == GAMES[key]['mode'] for m in modes)
    return row, key if ready else '', selected


def _properties(service, pid):
    return Path(service.app.dependencies.tools) / 'community-cb-associations' / pid / 'cbservers/user/properties.json'


def sweep(service, pid, key, now=time.time):
    """Removes GameDeck's launch option once it is older than a launch takes. Returns True when the file changed."""
    path, name = _properties(service, pid), key + '-launch-options'
    try:
        if not path.is_file():
            return False
        data = json.loads(safe_read_bytes(path, ctx=service.app.user, max_bytes=MAX_PROPERTIES))   # a link is refused there
        value = data.get(name) if isinstance(data, dict) else None
        ours = OURS.search(value) if isinstance(value, str) else None
        if not ours or 0 <= now() - int(ours.group(1) or ours.group(2)) < EXPIRY:
            return False
        rest = value[:ours.start()]
        if rest:
            data[name] = rest      # what someone typed in the launcher's own setting stays
        else:
            data.pop(name)
        safe_atomic_write(path, json.dumps(data, indent=4).encode('utf-8'), path.stat().st_mode & 0o777, ctx=service.app.user)
        return True
    except (OSError, ValueError, RecursionError):
        return False


def _reason(key, row):
    return 'password' if row['password'] else 'count' if row['over'] else 'version' if row['revision'] != GAMES[key]['protocol'] else ''


def servers(service, pid, force=False):
    _, key, _ = association(service, pid)
    if not key:
        return {'ok': True, 'supported': False, 'reason': cj.unsupported(), 'items': []}
    sweep(service, pid, key)
    rows = [dict(row) for row in directory(key, force is True)]
    for row in rows:
        row['mode'], row['reason'], row['ping'] = GAMES[key]['mode'], _reason(key, row), row['ms']
        row['compatible'] = not row['reason']
        row['full'] = bool(row['max']) and row['players'] + row['bots'] >= row['max']
        # A server that may refuse the game's key, or whose mod the game must first download (hours for the first one
        # tried on Modern Warfare 2), comes after the others that have people; the empty ones last.
        row['after'] = int(any(row[cost] for cost in GAMES[key]['costs']))
    # Those one can enter first, people before empty rooms, the most peopled on top: what is cut at the end is empty.
    rows.sort(key=lambda row: (not row['compatible'], row['full'], row['after'] if row['players'] else 2 + row['after'], -row['players'], row['name'].lower()))
    return {'ok': True, 'supported': True, 'revision': None, 'source': tr(SOURCE, 'Public list of the game'), 'note': tr(NOTES.get(key, ''), NOTES_EN.get(key, '')), 'total': len(rows),
            'items': [{name: row[name] for name in cj.SHOWN} for row in rows[:cj.LISTED]]}


def _cached(key, clock=time.monotonic, within=cj.TRUST):
    with _LOCK:
        known = _CACHE.get(key)
    return known[1] if known and clock() - known[0] < within else []


def pings(service, pid):
    """The distances measured when the list was read: the round trip of each server's own answer."""
    _, key, _ = association(service, pid)
    return {'ok': True, 'pings': {row['address']: row['ms'] for row in _cached(key)} if key else {}, 'measured': 0}


def pictures(service, pid, maps):
    from . import community_map_image
    _, key, selected = association(service, pid)
    listed = {row['map'] for row in _cached(key)} if key else set()
    wanted = [name for name in (maps if isinstance(maps, list) else [])[:48] if isinstance(name, str)]
    return {'ok': True, 'images': community_map_image.pictures(selected.get('install_root'), [(key, name) for name in dict.fromkeys(wanted) if name in listed])}


def find(service, where):
    """`(pid, mode, row)` of the one CB Launcher association whose list holds this address, else None."""
    pairs = []
    for pid, row in sorted(service.store.load().items()):
        if not isinstance(row, dict) or row.get('launcher_id') != 'cb-launcher':
            continue
        try:
            key = association(service, pid)[1]
            known = next((item for item in (_cached(key) or directory(key)) if item['address'] == where), None) if key else None
        except (ValueError, OSError, TypeError, KeyError):
            continue
        if known is not None:
            pairs.append((pid, GAMES[key]['mode'], dict(known, reason=_reason(key, known))))
    return pairs[0] if len(pairs) == 1 else None


def player_name(shown, account_id):
    """One word a game takes as a name on its command line, from the name Steam shows: letters without their accents,
    digits, « _ », « - » and « . », fifteen at most; « Joueur » and four digits when fewer than three are left."""
    plain = unicodedata.normalize('NFKD', shown if isinstance(shown, str) else '')[:256]
    word = re.sub(r'[^A-Za-z0-9_.-]', '', re.sub(r'\s+', '_', plain.strip()))[:15].strip('_.-')
    return word if len(word) >= 3 else 'Joueur%04d' % (account_id % 10000)


def unnamed(service, key, selected):
    """True when the game's own file still holds the name the client gives everyone (or none): the servers' guards
    send such a player away (« Your name is not allowed on this server », measured). A file
    that cannot be read says nothing: the name someone may have chosen is never replaced on a doubt."""
    game = GAMES[key]
    if not game.get('config'):
        return False
    path = Path(str(selected.get('install_root') or '')) / game['config']
    try:
        if not path.is_file():
            return not path.exists()          # no file: the client never ran its menu and will start with the default name
        found = NAMED.findall(safe_read_bytes(path, ctx=service.app.user, max_bytes=MAX_CONFIG))   # a link is refused there
    except (OSError, ValueError):
        return False
    return not found or found[-1].decode('latin-1').strip().lower() in ('', game['unnamed'])


def join(service, pid, account_id, where, player='', now=time.time, timer=threading.Timer):
    if type(account_id) is not int or not 0 < account_id <= 0xffffffff:
        raise ValueError(tr('Compte Steam actif requis', 'Active Steam account required'))
    if not isinstance(where, str) or not cj.ADDRESS.fullmatch(where):
        raise ValueError(tr('Adresse de serveur invalide', 'Invalid server address'))
    with service.lock:
        row, key, selected = association(service, pid)
        if not key:
            raise ValueError(cj.unsupported())
        app_id = (row.get('shortcuts') or {}).get(str(account_id))
        if type(app_id) is not int:
            raise ValueError(tr('Raccourci Steam absent : utiliser d’abord « Vérifier le raccourci ».', 'No Steam shortcut: first use “Check the shortcut”.'))
        # Never an address typed or supplied by a caller: only one the game's masters just listed.
        known = next((item for item in _cached(key) if item['address'] == where), None)
        if known is None:
            raise ValueError(tr('Serveur absent de la liste : l’actualiser, puis choisir de nouveau ce serveur.', 'Server missing from the list: refresh it, then choose the server again.'))
        if known['password']:
            raise ValueError(tr('Ce serveur demande un mot de passe : le rejoindre depuis le jeu.', 'This server asks for a password: join it from the game.'))
        if _reason(key, known) == 'count':
            raise ValueError(tr('Ce serveur annonce plus de joueurs que le jeu n’en accepte : il ne répond pas aux connexions.', 'This server announces more players than the game accepts: it does not answer connections.'))
        if _reason(key, known):
            raise ValueError(tr('Ce serveur demande une autre version du jeu : le rejoindre depuis le jeu.', 'This server asks for another version of the game: join it from the game.'))
        path, name = _properties(service, pid), key + '-launch-options'
        if path.is_symlink() or not path.is_file():
            raise ValueError(tr('Lancer une première fois ce jeu avant de rejoindre un serveur depuis le Catalogue.', 'Launch this game once before joining a server from the Catalog.'))
        try:
            data = json.loads(safe_read_bytes(path, ctx=service.app.user, max_bytes=MAX_PROPERTIES))
        except (ValueError, RecursionError):
            data = None
        if not isinstance(data, dict):
            raise ValueError(tr('Réglages du client illisibles : rejoindre ce serveur depuis le jeu.', 'Launcher settings unreadable: join this server from the game.'))
        kept = data.get(name) if isinstance(data.get(name), str) else ''
        kept = OURS.sub('', kept)[:400]
        named = player_name(player, account_id) if unnamed(service, key, selected) else ''
        data[name] = (kept + ' ' if kept else '') + GAMES[key]['option'].format(at=int(now()), where=where) + (' +set name ' + named if named else '')
        safe_atomic_write(path, json.dumps(data, indent=4).encode('utf-8'), path.stat().st_mode & 0o777, ctx=service.app.user)
        with service.store.lock:
            state = service.store.load()
            if isinstance(state.get(pid), dict):
                state[pid]['last_join'] = {'address': where, 'name': known['name'], 'map': known['map'], 'gametype': known['gametype'],
                                           'mode': GAMES[key]['mode'], 'players': known['players'], 'max': known['max'], 'at': int(now())}
                service.store.save(state)
    # The launcher reads the setting when it starts and never removes it: GameDeck does, once the launch is behind.
    pending = timer(EXPIRY + 5, sweep, args=(service, pid, key))
    pending.daemon = True
    pending.start()
    return {'ok': True, 'pair_id': pid, 'app_id': app_id, 'mode': GAMES[key]['mode'], 'address': where, 'name': known['name'], 'player': named}
