"""Odamex with Freedoom: the IWAD from the pinned Freedoom zip, the Flathub client
installed for the user only when absent, its arguments; and the public servers, read from the Odamex master and from
each server with the launcher protocol of odalpapi 12.4 (UDP, little-endian), as Odalaunch reads them.

GameDeck never uninstalls a Flatpak it did not install, nor a runtime that was there before (`flatpak.json`).
"""
import hashlib
import json
import socket
import struct
import time
import zipfile
from pathlib import Path

from .managed_runtime_tree import ensure_dir
from .user_io import safe_atomic_write, safe_read_bytes

APP, MASTER = 'net.odamex.Odamex', ('master1.odamex.net', 15000)
MASTER_CHALLENGE, SERVER_CHALLENGE, VERSION, PROTOCOL = 777123, 0xAD011002, 12 * 256 + 4 * 10, 8
GAMETYPES = ('Coop', 'Deathmatch', 'Team DM', 'CTF', 'Horde')
MAJOR = 12   # servers of another major version refuse this client (the 13.0 « Development Branch »)


class Reader:
    def __init__(self, data):
        self.data, self.at = data, 0

    def take(self, size):
        if self.at + size > len(self.data):
            raise ValueError('short')
        part = self.data[self.at:self.at + size]; self.at += size
        return part

    def u8(self): return self.take(1)[0]
    def u16(self): return struct.unpack('<H', self.take(2))[0]
    def u32(self): return struct.unpack('<I', self.take(4))[0]

    def text(self, limit=256):
        end = self.data.find(b'\0', self.at, self.at + limit + 1)
        if end < 0:
            raise ValueError('text')
        value = self.data[self.at:end].decode('latin-1'); self.at = end + 1
        return value

    def hexa(self):
        return self.take(self.u8()).hex()


def master_list(data, limit=512):
    """Addresses the master's answer lists: `[(ip, port)]`; [] for anything else."""
    try:
        r = Reader(data)
        if r.u32() != MASTER_CHALLENGE:
            return []
        count = struct.unpack('<h', r.take(2))[0]
        return [('.'.join(str(b) for b in r.take(4)), r.u16()) for _ in range(max(0, min(count, limit)))]
    except ValueError:
        return []


def server_info(data):
    """One server's answer as a dict (name, map, IWAD and PWADs, players, version…), or None when it is not one."""
    try:
        r = Reader(data)
        tag = r.u32()
        if (tag >> 20) & 0xFFF != 0xAD0 or (tag >> 16) & 0xF != 3 or (tag >> 12) & 0xF != 2 or tag & 0xFFFF0FFF == 2:
            return None
        version, protocol = r.u32(), r.u32()
        r.u32(); r.u32()                       # time, real protocol
        r.text() if protocol >= 7 else r.u32()  # revision
        cvars = {}
        for _ in range(r.u8()):
            name, kind = r.text(), r.u8()
            cvars[name] = True if kind == 1 else r.u8() if kind == 2 else r.u16() if kind == 3 else r.u32() if kind == 4 else r.text() if kind in (5, 6) else None
        password, current = r.hexa(), r.text()
        if protocol < 6 or cvars.get('sv_timelimit'):
            r.u16()
        if cvars.get('sv_gametype') in (2, 3):
            for _ in range(r.u8()):
                r.text(); r.u32(); r.u16()
        [r.text() for _ in range(r.u8())]      # DeHackEd patches
        wads = []
        for _ in range(r.u8()):
            wads.append(r.text()); r.hexa()
        players = r.u8()
    except (ValueError, struct.error):
        return None
    return {'version': (version // 256, (version % 256) // 10, (version % 256) % 10), 'name': str(cvars.get('sv_hostname') or ''),
            'map': current, 'wads': wads[:16], 'players': players, 'max': cvars.get('sv_maxplayers') if type(cvars.get('sv_maxplayers')) is int else 0,
            'password': bool(password), 'gametype': cvars.get('sv_gametype') if type(cvars.get('sv_gametype')) is int else 0}


def read(budget=3.0, master=MASTER, sock=None, clock=time.monotonic):
    """Every server the master lists that answered within the budget: `[dict(address=…, **server_info)]`."""
    own = sock is None
    sock = sock or socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.settimeout(0.25)
        sock.sendto(struct.pack('<I', MASTER_CHALLENGE), (socket.gethostbyname(master[0]), master[1]))
        end, wanted, found = clock() + budget, {}, []
        while clock() < end:
            try:
                data, origin = sock.recvfrom(16384)
            except socket.timeout:
                continue
            if not wanted and origin[1] == master[1]:
                for host, port in master_list(data):
                    wanted[(host, port)] = True
                    sock.sendto(struct.pack('<IIII', SERVER_CHALLENGE, VERSION, PROTOCOL, 0), (host, port))
                continue
            if wanted.pop(tuple(origin[:2]), None):
                info = server_info(data)
                if info:
                    found.append(dict(info, address=f'{origin[0]}:{origin[1]}'))
                if not wanted:
                    break
        return found
    except OSError:
        raise ValueError('master') from None
    finally:
        if own:
            sock.close()


def rows(raw, recipe):
    """Odamex servers: the same major version, the IWAD this content has; a server that asks DOOM II says so."""
    from .community_join import address, clean
    from .i18n import tr
    found = []
    for item in (raw if isinstance(raw, list) else [])[:1000]:
        host, _, port = str(item.get('address') or '').rpartition(':') if isinstance(item, dict) else ('', '', '')
        where = address(host, int(port)) if port.isdigit() else ''
        if not where:
            continue
        wads = [str(w) for w in item.get('wads') or [] if isinstance(w, str)]
        iwad = next((w for w in wads if w.lower() != 'odamex.wad'), '')
        version = item.get('version') if isinstance(item.get('version'), tuple) and len(item['version']) == 3 else (0, 0, 0)
        reason = 'version' if version[0] != MAJOR else 'iwad' if iwad.lower() != recipe['iwad'] else 'password' if item.get('password') is True else ''
        count = lambda key: item[key] if type(item.get(key)) is int and 0 <= item[key] <= 255 else 0
        extra = [w for w in wads if w not in ('ODAMEX.WAD', 'odamex.wad', iwad)]
        found.append({'address': where, 'name': clean(item.get('name'), 80) or where, 'map': clean(item.get('map'), 16), 'map_name': '',
                     'gametype': '', 'mode_name': GAMETYPES[item['gametype']] if item.get('gametype') in range(len(GAMETYPES)) else '',
                     'players': count('players'), 'max': count('max'), 'bots': 0, 'hardcore': False, 'round': None,
                     'description': clean(' · '.join(extra), 120),
                     'password': item.get('password') is True, 'reason': reason, 'mode': '', 'after': 0,
                      'why': (tr('Il faut ', 'Needs ') + iwad) if reason == 'iwad' and iwad else ''})
    return found


def _runner(manager, run):
    return run or (lambda cmd, timeout: (manager.user.run if manager.user else __import__('subprocess').run)(cmd, capture_output=True, text=True, timeout=timeout))


def note_path(space):
    """One note for every Odamex content: what was there before GameDeck installed the client."""
    return Path(space).parent / 'odamex-flatpak.json'


def prepare(manager, space, name, recipe, run=None, home=None):
    """The IWAD out of the zip (checked), the player's name, then the client from Flathub when it is not there."""
    space = Path(space); wads = space / 'wads'
    ensure_dir(manager, wads)
    target = wads / recipe['iwad']
    if not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest() != recipe['iwad_sha256']:
        with zipfile.ZipFile(space / recipe['file']) as archive:
            data = archive.read(recipe['iwad_member'])
        if hashlib.sha256(data).hexdigest() != recipe['iwad_sha256']:
            raise RuntimeError('IWAD')
        safe_atomic_write(target, data, 0o644, ctx=manager.user)
    safe_atomic_write(space / 'player.json', json.dumps({'name': name}).encode(), 0o644, ctx=manager.user)
    run, note = _runner(manager, run), note_path(space)
    before = run(['flatpak', 'info', APP], 30).returncode == 0
    if before and note.exists():
        return True
    runtimes = set(run(['flatpak', 'list', '--user', '--runtime', '--columns=ref'], 60).stdout.split())
    folder = Path(home or getattr(manager, 'home', Path.home())) / '.odamex'
    if not before:
        run(['flatpak', 'remote-add', '--user', '--if-not-exists', 'flathub', 'https://flathub.org/repo/flathub.flatpakrepo'], 120)
        done = run(['flatpak', 'install', '--user', '--noninteractive', '-y', 'flathub', APP], 1800)
        if done.returncode:
            raise RuntimeError((done.stderr or done.stdout or 'flatpak')[-300:])
    added = sorted(set(run(['flatpak', 'list', '--user', '--runtime', '--columns=ref'], 60).stdout.split()) - runtimes)
    safe_atomic_write(note, json.dumps({'preinstalled': before, 'runtimes_added': added, 'odamex_dir_before': folder.exists()}).encode(), 0o644, ctx=manager.user)
    return True


def release(manager, space, others, run=None, home=None):
    """When the last Odamex space goes: the client and the runtimes GameDeck added, never what was there before.
    Returns what was removed."""
    note = note_path(space)
    if others or not note.exists():
        return []
    try:
        data = json.loads(safe_read_bytes(note, max_bytes=8192))
    except (OSError, ValueError):
        return []
    run, removed = _runner(manager, run), []
    if data.get('preinstalled') is False:
        for ref in [APP, *[r for r in data.get('runtimes_added') or [] if isinstance(r, str) and r.count('/') == 2]]:
            if run(['flatpak', 'uninstall', '--user', '--noninteractive', '-y', *(('--delete-data',) if ref == APP else ()), ref], 600).returncode == 0:
                removed.append(ref)   # a runtime another application uses now stays: flatpak refuses it
        if data.get('odamex_dir_before') is False:
            import shutil
            shutil.rmtree(Path(home or getattr(manager, 'home', Path.home())) / '.odamex', ignore_errors=True)
            removed.append('~/.odamex')
    note.unlink(missing_ok=True)
    return removed


def arguments(space, recipe, fuse=True):
    space = Path(space)
    try:
        name = json.loads(safe_read_bytes(space / 'player.json', max_bytes=4096)).get('name') or ''
    except (OSError, ValueError, AttributeError):
        name = ''
    clean = ''.join(ch for ch in str(name) if ch.isalnum() or ch in '_.-')[:15]
    return ['/usr/bin/flatpak', 'run', APP, 'client', '-iwad', str(space / 'wads' / recipe['iwad']), *(('+set', 'cl_name', clean) if clean else ())]
