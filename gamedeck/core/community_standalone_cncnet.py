"""CnCNet Tiberian Sun (partial: the client and its lobby, no « Rejoindre » from GameDeck).

The official installer (pinned size and SHA-256) runs once, silently, under UMU in a private prefix of the space; it
is removed afterwards. Before the first launch GameDeck merges into `TS/SUN.ini` what lets the client open without a
keyboard (the name GameDeck uses for the other community launchers, the screen's size, the first-run questions
answered) and declines the client's compatibility fix in the prefix's registry. A key the file has is never changed.
The lobby is an IRC channel with CnCNet tunnels: there is no server address to join from GameDeck; the card says how
many players are on CnCNet for Tiberian Sun (public status, read at most every five minutes).
"""
import re
import threading
import time
from pathlib import Path

from .user_io import safe_atomic_write, safe_read_bytes

GAMEID, TOOL = 'umu-gamedeck-cncnet-ts', 'GE-Proton11-12'
REGISTRY = ('HKCU\\Software\\Tiberian Sun Client', 'TSCompatFixDeclined', 'Yes')
DESKTOP = 'drive_c/users/steamuser/Desktop/CnCNet Tiberian Sun Client.lnk'
STATUS, STATUS_KEY, STATUS_TTL = 'https://api.cncnet.org/status', 'cncnet5_ts', 300.0
_STATUS, _LOCK = {'at': float('-inf'), 'count': None}, threading.Lock()


def wanted(name='', screen=(1920, 1080)):
    rows = [('Options', 'IsFirstRun', 'False'), ('Options', 'PrivacyPolicyAccepted', 'True'), ('Options', 'Win8Compat', 'No'),
            ('MultiPlayer', 'SkipConnectDialog', 'True'), ('Video', 'ScreenWidth', str(screen[0])), ('Video', 'ScreenHeight', str(screen[1]))]
    return rows + ([('MultiPlayer', 'Handle', name)] if name else [])


def handle(name):
    """A handle IRC accepts: letters, digits and `_-[]`, sixteen at most."""
    return re.sub(r'[^A-Za-z0-9_\-\[\]]', '', name if isinstance(name, str) else '')[:16]


def merge_ini(text, rows):
    """`text` (INI) with each (section, key, value) it lacks; keys it has, unknown keys and comments stay. LF ends."""
    lines = text.replace('\r\n', '\n').split('\n') if text else []
    if lines and lines[-1] == '':
        lines.pop()
    for section, key, value in rows:
        head = next((i for i, line in enumerate(lines) if line.strip().lower() == '[' + section.lower() + ']'), None)
        if head is None:
            lines += (([''] if lines else []) + ['[' + section + ']', key + '=' + value])
            continue
        end = next((i for i in range(head + 1, len(lines)) if lines[i].strip().startswith('[')), len(lines))
        if any(line.split('=', 1)[0].strip().lower() == key.lower() for line in lines[head + 1:end] if '=' in line):
            continue
        last = max((i for i in range(head, end) if lines[i].strip()), default=head)
        lines.insert(last + 1, key + '=' + value)
    return '\n'.join(lines) + '\n'


def tool(compat):
    """The Proton UMU is given: GE-Proton11-12 when installed, else the newest GE-Proton, else UMU's own ('')."""
    try:
        tools = compat.discover() if compat else []
    except Exception:
        tools = []
    pick = next((t for t in tools if t['name'].startswith(TOOL)), None) or next((t for t in tools if t['name'].startswith('GE-Proton')), None)
    return pick['path'] if pick else ''


def environment(space, proton, display=None):
    """UMU's variables. Without a display the silent installer waited for ever: it gets Steam's (`:0`
    under gamescope); /VERYSILENT shows no window on it."""
    import os
    return {'WINEPREFIX': str(Path(space) / 'pfx'), 'GAMEID': GAMEID, 'STORE': 'none', 'DISPLAY': display or os.environ.get('DISPLAY') or ':0',
            **({'PROTONPATH': proton} if proton else {})}


def prepare(manager, space, name, recipe, run=None, proton=None, umu='umu-run'):
    """Install once (silent), drop the installer and its desktop link, then merge SUN.ini and the registry value."""
    import os
    space = Path(space); ts = space / 'TS'
    run = run or (lambda cmd, env, timeout: (manager.user.run if manager.user else __import__('subprocess').run)(
        cmd, env={**os.environ, **env}, capture_output=True, text=True, timeout=timeout))
    env = environment(space, tool(getattr(manager, 'compat', None)) if proton is None else proton)
    if not (ts / 'TiberianSun.exe').is_file():
        done = run([umu, str(space / recipe['file']), '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NOICONS', '/DIR=Z:' + str(ts).replace('/', '\\')], env, 900)
        if not (ts / 'TiberianSun.exe').is_file():
            from .i18n import tr
            raise RuntimeError(tr('L’installateur de CnCNet n’a pas posé le client ; réessayer : l’installateur déjà téléchargé resservira.', 'CnCNet’s installer did not place the client; try again, the installer already downloaded will be used again.'))
        run([umu, 'reg', 'add', REGISTRY[0], '/v', REGISTRY[1], '/d', REGISTRY[2], '/f'], env, 300)
    for path in (space / recipe['file'], space / 'pfx' / DESKTOP):
        try:
            if path.is_file() and not path.is_symlink():
                path.unlink()
        except OSError:
            pass
    ini = ts / 'SUN.ini'
    try:
        current = safe_read_bytes(ini, ctx=manager.user, max_bytes=1024 * 1024).decode('utf-8', 'replace') if ini.exists() else ''
    except (OSError, ValueError):
        return False
    fresh = merge_ini(current, wanted(handle(name)))
    if fresh != current:
        safe_atomic_write(ini, fresh.encode('utf-8'), 0o644, ctx=manager.user)
    return True


def online(fetch=None, clock=None):
    """Players on CnCNet for Tiberian Sun, or None when the public status cannot be read now."""
    clock = clock or time.monotonic
    with _LOCK:
        if clock() - _STATUS['at'] < STATUS_TTL:
            return _STATUS['count']
    try:
        from .secure_fetch import fetch_json
        raw, _ = (fetch or fetch_json)(STATUS, headers={'Accept': 'application/json', 'User-Agent': 'GameDeck'}, timeout=5, max_bytes=65536)
        count = raw.get(STATUS_KEY) if isinstance(raw, dict) and type(raw.get(STATUS_KEY)) is int and 0 <= raw[STATUS_KEY] < 100000 else None
    except Exception:
        count = None
    with _LOCK:
        _STATUS.update(at=clock(), count=count)
    return count
