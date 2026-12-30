"""A room opened by its code, said to a friend's console.

The joins the two consoles made by hand are made again through DeckLink. ROUNDS
plays online through rooms named by a code of six letters: the host reads it on the screen, the friend types it.
Measured on a console: the game writes the code in its own log when the room opens —
« Create room: DDPETO », « Joined room: DDPETO », « Room joined successfully » — and nothing more while it waits;
when the room is left, the scene changes and the log goes on with « Unloading 5 Unused Serialized files ». Steam holds
no lobby for such a room. Between two consoles: a friend entering writes « PlayerJoined » — the room
still waits for the host —, then the match starts with « LOADING SCENE »; the code was still announced during the
match. A room whose match has started is no longer one to join.

What is said: the code, the game. The code is read from the end of the log of a game of this table while it runs,
never asked of the game or of the network. A friend's console starts its own copy and is told where to type the
code: the game has no argument to enter a room by itself, and GameDeck types nothing into a game.
"""
import os
import re
from pathlib import Path

from .lan_party import _store_appid, find, profiles
from .user_io import safe_open_read_binary
from .i18n import tr

# Official store AppID -> the game's log under the player's Windows profile, and what it writes about a room.
GAMES = {1557740: {'log': 'AppData/LocalLow/Landfall Games/ROUNDS/Player.log',
                   'created': re.compile(rb'^Create room: ([A-Z]{4,8})\r?$', re.M), 'open': b'Room joined successfully',
                   'closed': re.compile(rb'^(?:Unloading \d+ Unused Serialized files|LOADING SCENE\r?$)', re.M),
                   'note': 'ONLINE, puis Entrée, le code {code}, Entrée (clavier de Steam : STEAM + X).',
                   'note_en': 'ONLINE, then Enter, the code {code}, Enter (Steam keyboard: STEAM + X).'}}
CODE = re.compile(r'[A-Z0-9]{4,8}')
TAIL = 64 * 1024


def _log(app, game, relative):
    """The game's log, when exactly one player profile of its prefix holds it."""
    found = [profile / relative for profile in profiles(app, game)]
    found = [path for path in found if path.is_file() and not path.is_symlink()]
    return found[0] if len(found) == 1 else None


def _tail(path, ctx=None):
    """The last 64 KB of the player's own file; a link is not followed."""
    with safe_open_read_binary(path, ctx=ctx) as handle:
        handle.seek(max(0, os.fstat(handle.fileno()).st_size - TAIL))
        return handle.read(TAIL)


def open_code(data, row):
    """The code of the room the log says is open: created, joined, and nothing after that closes it."""
    last = None
    for last in row['created'].finditer(data):
        pass
    if last is None:
        return ''
    after = data[last.end():]
    if row['open'] not in after or row['closed'].search(after):
        return ''
    return last.group(1).decode('ascii')


def hosted(app, app_id, since=0):
    """`{'capable': bool, 'roomInfo': {...} | None}` for the game whose Steam shortcut is `app_id`.

    `since`: when this launch of the game began, when the interface saw it start. The game writes a new log a few
    seconds into each start; until then the file is the one of the session before. Between two consoles, a guest's game just started was announced for ten seconds with the code of the room
    that console had hosted a quarter of an hour earlier. A log not written since this launch began says nothing."""
    from .presence_activity import _game
    game = _game(app, app_id) if type(app_id) is int and 0x80000000 <= app_id <= 0xffffffff else None
    store = _store_appid(app.catalog.by_appid(app_id)) if game else 0
    row = GAMES.get(store)
    if not row:
        return {'capable': False, 'roomInfo': None}
    path, code = _log(app, game, row['log']), ''
    if path is not None:
        try:
            fresh = not (isinstance(since, (int, float)) and since > 0) or path.stat().st_mtime >= since - 2
            code = open_code(_tail(path, getattr(app, 'user', None)), row) if fresh else ''
        except (OSError, ValueError):
            code = ''
    return {'capable': True, 'roomInfo': {'code': code, 'store_appid': store, 'game': str(game.get('title') or '')[:120]} if code else None}


def read(room):
    """The description a friend's console sent, kept only when it names a game of this table and a code: `(row, code,
    store_appid)` or None."""
    if not isinstance(room, dict):
        return None
    store, code = room.get('store_appid'), room.get('code')
    row = GAMES.get(store) if type(store) is int else None
    if not row or not isinstance(code, str) or not CODE.fullmatch(code):
        return None
    return row, code, store


def prepare(app, room):
    """This console's own copy of the game, and what the player has to do in it. Nothing is written."""
    told = read(room)
    if told is None:
        return {'ok': False, 'error': tr('Salon invalide.', 'Invalid lobby.')}
    row, code, store = told
    copy = find(app, store, room.get('game') if isinstance(room.get('game'), str) else '')
    if copy is None:
        return {'ok': True, 'known': False}
    return {'ok': True, 'known': True, 'app_id': copy[1], 'title': str(copy[0].get('title') or '')[:120], 'note': tr(row['note'], row['note_en']).format(code=code)}
