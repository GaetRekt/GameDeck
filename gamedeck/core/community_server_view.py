"""What a public server says of itself, for the screen: the map and the mode by their names, the round of a zombies
game, and how far the server is.

The list of servers is to be more detailed, filtered and coloured. The public
directory gives engine codes (`mp_hillside_ss`, `zclassic`) and, in `codInfo`, the rules of the game as `\\key\\value`
pairs — among them the round a zombies game has reached. The names come from a table of the maps and modes the
games ship with; a map or a mode that is not in it — a custom one — is shown by its own code, tidied.

The distance is the round trip of one echo request to the server's host, the same for every client. Measured from a
desktop: 22 hosts of 30 answered, between 13 and 198 ms; the games' own status query is answered by
two clients of seven only. A host that does not answer has no distance; nothing is guessed.
"""
import json
import re
import select
import socket
import struct
import time
from pathlib import Path

_NAMES = None
_RULE = re.compile(r'\\([A-Za-z_]{1,24})\\([^\\]{0,64})')
_CODE = re.compile(r'[a-z0-9_]{1,48}')
PREFIXES = ('mp_', 'zm_', 'nazi_zombie_', 'zombie_cod5_', 'zombie_')
PING_BUDGET, PING_HOSTS = 1.2, 200


def _names():
    global _NAMES
    if _NAMES is None:
        try:
            data = json.loads(Path(__file__).with_name('community_server_names.json').read_text(encoding='utf-8'))
        except (OSError, ValueError):
            data = {}
        _NAMES = data if isinstance(data, dict) else {}
    return _NAMES


def map_name(game, code):
    """« Getaway » for `mp_hillside_ss`; for a map that is not in the table, its code without the engine's prefix."""
    if not isinstance(code, str) or not code:
        return ''
    known = (_names().get('maps') or {}).get(game) or {}
    if code in known:
        return str(known[code])
    tail = next((code[len(prefix):] for prefix in PREFIXES if code.startswith(prefix) and len(code) > len(prefix)), code)
    return tail.replace('_', ' ').strip().title()[:40] if _CODE.fullmatch(code) else code[:40]


def mode_name(game, code):
    """« Domination » for `dom`; for a mode that is not in the table, its code in capitals."""
    if not isinstance(code, str) or not code:
        return ''
    modes = _names().get('modes') or {}
    return str((modes.get(game) or {}).get(code) or (modes.get('*') or {}).get(code) or code.upper()[:24])


def round_of(cod_info):
    """The round a game says it has reached, between 1 and 999; 0 when it says none."""
    if not isinstance(cod_info, str):
        return 0
    for key, value in _RULE.findall(cod_info[:512]):
        if key == 'rounds' and value.isdigit() and 0 < int(value) < 1000:
            return int(value)
    return 0


def _echo(sequence):
    body = b'gamedeck'
    def checksum(data):
        total = sum(struct.unpack('!%dH' % (len(data) // 2), data))
        total = (total >> 16) + (total & 0xffff)
        return ~(total + (total >> 16)) & 0xffff
    head = struct.pack('!BBHHH', 8, 0, 0, 0x4744, sequence & 0xffff)
    return struct.pack('!BBHHH', 8, 0, checksum(head + body), 0x4744, sequence & 0xffff) + body


def distances(hosts, budget=PING_BUDGET, open_socket=None, clock=time.monotonic):
    """`{host: milliseconds}` for the hosts that answered one echo request within the budget. One request per host,
    two hundred hosts at most; a console that may not send them measures nothing."""
    wanted = list(dict.fromkeys(host for host in hosts if isinstance(host, str)))[:PING_HOSTS]
    if not wanted:
        return {}
    try:
        sock = (open_socket or (lambda: socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_ICMP)))()
    except OSError:
        return {}
    sent, found = {}, {}
    try:
        sock.setblocking(False)
        for index, host in enumerate(wanted):
            try:
                sock.sendto(_echo(index), (host, 0))
                sent[host] = clock()
            except OSError:
                continue
        end = clock() + budget
        while len(found) < len(sent) and clock() < end:
            ready, _, _ = select.select([sock], [], [], max(0.0, end - clock()))
            if not ready:
                break
            try:
                _, (host, *_rest) = sock.recvfrom(1024)
            except OSError:
                continue
            if host in sent and host not in found:
                found[host] = max(1, min(999, round((clock() - sent[host]) * 1000)))
    finally:
        sock.close()
    return found
