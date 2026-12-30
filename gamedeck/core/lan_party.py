"""A game hosted on the local network, said to a friend's console and joined from it.

A join between two consoles goes through DeckLink instead of being typed by hand.
Stardew Valley, for example: once « Host » is chosen the game listens on UDP 24642; the guest goes to
Co-op › Join LAN Game and types the host's address with the game's own keyboard. The game keeps the last address
typed in `startup_preferences` (`lastEnteredIP`) and shows it again the next time.

Hosting — the port of a game of this table is bound on this console while that game runs. What is then said: the
console's private IPv4 address on its network, the port, the game. Joining — the address received must be a private
or loopback IPv4 literal that is not this console's own, and the port the game's own; it is written where the game
keeps it, nothing else of that file changes, and the interface starts the game. A game that is not in the table is
neither announced nor prefilled; a game with no launch argument to enter by itself is left three presses from the
party, and the answer says so.
"""
import ipaddress
import re
import socket
from pathlib import Path

from .catalog import normalize_title
from .user_io import safe_atomic_write, safe_read_bytes
from .i18n import tr

# Official store AppID -> where the game listens when it hosts, where it keeps the address a guest typed, and what is
# left for the guest to do. Measured games only.
GAMES = {413150: {'port': 24642, 'protocol': 'udp', 'keeps': 'stardew',
                  'note': 'Co-op › Join LAN Game : l’adresse de l’ami est déjà saisie, il reste à valider.',
                  'typed': 'Co-op › Join LAN Game : saisir l’adresse {address}.',
                  'note_en': 'Co-op › Join LAN Game: your friend’s address is already typed in, confirm.',
                  'typed_en': 'Co-op › Join LAN Game: type the address {address}.'}}
ADDRESS = re.compile(r'(?:\d{1,3}\.){3}\d{1,3}')
_KEPT = re.compile(rb'<lastEnteredIP\s*/>|<lastEnteredIP>[^<]{0,64}</lastEnteredIP>')
MAX_PREFS = 1024 * 1024
_LOCAL = tuple(ipaddress.IPv4Network(n) for n in ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16'))
_LOOPBACK = ipaddress.IPv4Network('127.0.0.0/8')


def private(text, loopback=False):
    """The IPv4 address `text` names when it is a private one (or a loopback one when allowed), else None."""
    if not isinstance(text, str) or not ADDRESS.fullmatch(text):
        return None
    try:
        found = ipaddress.IPv4Address(text)
    except ValueError:
        return None
    if found in _LOOPBACK:
        return found if loopback else None
    return found if any(found in network for network in _LOCAL) else None   # `is_private` also holds broadcast and reserved ranges


def own_address(connect=None):
    """This console's address on its local network: the one its default route leaves from. No packet is sent."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            (connect or probe.connect)(('192.0.2.1', 9))
            found = private(probe.getsockname()[0])
    except OSError:
        return ''
    return str(found) if found else ''


def bound(port, protocol, root='/proc/net'):
    """Whether a socket of this console is bound to `port` (UDP) or listens on it (TCP)."""
    wanted = '%04X' % port
    for name in ((protocol, protocol + '6') if protocol in ('udp', 'tcp') else ()):
        try:
            lines = Path(root, name).read_text(encoding='ascii', errors='replace').splitlines()[1:]
        except OSError:
            continue
        for line in lines:
            fields = line.split()
            if len(fields) > 3 and fields[1].rsplit(':', 1)[-1].upper() == wanted and (protocol == 'udp' or fields[3].upper() == '0A'):
                return True
    return False


def _store_appid(entry):
    appid = entry.get('store_appid') if isinstance(entry, dict) else None
    return appid if type(appid) is int and 0 < appid < 0x80000000 else 0


def hosted(app, app_id, address=own_address, is_bound=bound):
    """`{'capable': bool, 'lanInfo': {...} | None}` for the game whose Steam shortcut is `app_id`."""
    from .presence_activity import _game
    game = _game(app, app_id) if type(app_id) is int and 0x80000000 <= app_id <= 0xffffffff else None
    store = _store_appid(app.catalog.by_appid(app_id)) if game else 0
    row = GAMES.get(store)
    if not row:
        return {'capable': False, 'lanInfo': None}
    where = address() if is_bound(row['port'], row['protocol']) else ''
    info = {'address': where, 'port': row['port'], 'protocol': row['protocol'], 'store_appid': store, 'game': str(game.get('title') or '')[:120]} if where else None
    return {'capable': True, 'lanInfo': info}


def read(lan):
    """The description a friend's console sent, kept only when every field is what this table and a local network
    allow: `(row, address, store_appid)`, or None."""
    if not isinstance(lan, dict):
        return None
    store, row = lan.get('store_appid'), None
    if type(store) is int:
        row = GAMES.get(store)
    where = private(lan.get('address'), loopback=True)
    if not row or where is None or lan.get('port') != row['port'] or type(lan.get('port')) is not int or lan.get('protocol') != row['protocol']:
        return None
    return row, str(where), store


def find(app, store_appid, title=''):
    """This console's own installed copy of that game, with its Steam shortcut: `(game, shortcut)` or None."""
    wanted = normalize_title(title) if isinstance(title, str) and title.strip() and len(title) <= 240 else ''
    by_title = None
    for game in app.library.list()[:2000]:
        if not isinstance(game, dict) or not isinstance(game.get('catalog_id'), str):
            continue
        entry = app.catalog.get(game['catalog_id'])
        if not isinstance(entry, dict) or entry.get('installed_game_id') != game.get('id'):
            continue
        shortcut = entry.get('steam_appid')
        if type(shortcut) is not int or not 0x80000000 <= shortcut <= 0xffffffff:
            continue
        own = _store_appid(entry)
        if own:
            if own == store_appid:
                return game, shortcut
            continue
        if wanted and by_title is None and wanted in {normalize_title(str(game.get('title') or '')), normalize_title(str(entry.get('title') or ''))}:
            by_title = (game, shortcut)
    return by_title


def profiles(app, game):
    """The player profiles of the game's Windows prefix: the one the library keeps for it, or — when it keeps none —
    the one GameDeck gives a game by default (`Games/GameDeck/Prefixes/<game>/<runner>`). The shared profile « Public »
    is not a player's. Measured on a console: Stardew Valley's record holds its prefix, ROUNDS's does not."""
    from .safety import safe_id
    kept = Path(str(game.get('prefix'))) if game.get('prefix') else None
    if kept is not None:
        roots = [kept] if kept.is_absolute() else []
    else:
        base = Path(app.steam.home) / 'Games/GameDeck/Prefixes' / safe_id(str(game.get('id') or 'game'))
        try:
            roots = [base / name for name in sorted(p.name for p in base.iterdir())[:8]]
        except OSError:
            roots = []
    found = []
    for root in roots:
        for users in (root / 'pfx/drive_c/users', root / 'drive_c/users'):
            try:
                found += [users / name for name in sorted(p.name for p in users.iterdir())[:8] if name != 'Public']
            except OSError:
                continue
    return found


def _kept_file(app, game, keeps):
    """The file in which the game keeps the address a guest typed, when there is exactly one."""
    if keeps != 'stardew':
        return None
    found = [profile / 'AppData/Roaming/StardewValley/startup_preferences' for profile in profiles(app, game)]
    if str(game.get('runner') or '') == 'native':
        found.append(Path(app.steam.home) / '.config/StardewValley/startup_preferences')
    found = [path for path in found if path.is_file() and not path.is_symlink()]
    return found[0] if len(found) == 1 else None


def prepare(app, lan, own=own_address):
    """Writes the friend's address where the game keeps it, for a game that is not running (the interface checked).
    `{'known': False}` when this console has no copy of the game; `prefilled` says whether the address is in place."""
    told = read(lan)
    if told is None:
        return {'ok': False, 'error': tr('Partie locale invalide.', 'Invalid local game.')}
    row, where, store = told
    if where == own():
        return {'ok': False, 'error': tr('Cette partie est hébergée par cette console.', 'This game is hosted by this console.')}
    copy = find(app, store, lan.get('game') if isinstance(lan.get('game'), str) else '')
    if copy is None:
        return {'ok': True, 'known': False}
    game, shortcut = copy
    title = str(game.get('title') or '')[:120]
    path, prefilled = _kept_file(app, game, row['keeps']), False
    if path is not None:
        try:
            data = safe_read_bytes(path, ctx=app.user, max_bytes=MAX_PREFS)
            if len(_KEPT.findall(data)) == 1:
                fresh = _KEPT.sub(b'<lastEnteredIP>' + where.encode('ascii') + b'</lastEnteredIP>', data)
                if fresh != data:
                    safe_atomic_write(path, fresh, path.stat().st_mode & 0o777, ctx=app.user)
                prefilled = True
        except (OSError, ValueError):
            prefilled = False
    return {'ok': True, 'known': True, 'app_id': shortcut, 'title': title, 'prefilled': prefilled,
            'note': tr(row['note'], row['note_en']) if prefilled else tr(row['typed'], row['typed_en']).format(address=where)}
