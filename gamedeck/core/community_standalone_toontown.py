"""Toontown Rewritten (The account is theirs to create, with their address).

The official Linux launcher is a Flatpak: GameDeck installs it for the user from the project's own `.flatpakref`
(pinned by size and SHA-256), only when it is not there already, and notes what it added (the application, the
runtimes) so that deleting the space removes that and nothing else. The account is typed by the person in the
launcher's window, never read nor typed by GameDeck; districts are chosen in the game. The card says how many toons
are on line (public population, read at most every five minutes).
"""
import json
import threading
import time
from pathlib import Path

from .user_io import safe_atomic_write, safe_read_bytes

APP = 'com.toontownrewritten.Launcher'
POPULATION, TTL = 'https://www.toontownrewritten.com/api/population', 300.0
_SEEN, _LOCK = {'at': float('-inf'), 'count': None}, threading.Lock()
PROFILE = {'id': 'toontown', 'name': 'Toontown Rewritten', 'game': 'Toontown Rewritten', 'configurable': True, 'standalone': True,
           'linux': 'Natif (Flatpak), sans Proton',
           'requirements': 'Gratuit, mais un compte Toontown Rewritten est nécessaire pour jouer : il se crée sur toontownrewritten.com, avec '
                           'votre adresse, et se saisit dans la fenêtre du launcher (Steam + X ouvre le clavier). GameDeck installe le launcher officiel '
                           '(Flatpak, pour l’utilisateur de la console) et ne lit ni ne saisit le compte. Les districts se choisissent dans le jeu. '
                           'Manette : gabarit clavier-souris de Steam, pointeur au stick droit.',
           'documentation': 'https://www.toontownrewritten.com/'}
SHOWN_EN = {'linux': 'Native (Flatpak), no Proton',
            'requirements': 'Free, but a Toontown Rewritten account is needed to play: it is created on toontownrewritten.com, with your address, '
                            'and typed in the launcher’s window (Steam + X opens the keyboard). GameDeck installs the official launcher (Flatpak, '
                            'for your user) and neither reads nor types the account. Districts are chosen in the game. '
                            'Controller: Steam’s keyboard-and-mouse template, pointer on the right stick.'}
CONTENTS = {'toontown:ttr': {'launcher': 'toontown', 'title': 'Toontown Rewritten', 'kind': 'flatpakref', 'file': 'launcher.flatpakref',
                             'url': 'https://cdn.toontownrewritten.com/launcher/linux/launcher.flatpakref', 'size': 1012,
                             'sha256': '53ec915617ea38d4a188e284b1779b9ff5d13576b2827c97229455489f349070', 'version': 'Launcher officiel (Flatpak)',
                             'join': '', 'directory': '', 'input': 'standalone-kbm-v1', 'peak': 2 * 1024 ** 3, 'process': 'Launcher',
                             'shown_size': 276 * 1024 ** 2, 'account': True}}   # the Flatpak; its KDE runtime (about 1 GB) only when missing


def _runner(manager, run):
    return run or (lambda cmd, timeout: (manager.user.run if manager.user else __import__('subprocess').run)(cmd, capture_output=True, text=True, timeout=timeout))


def note_path(space):
    return Path(space) / 'flatpak.json'


def prepare(manager, space, name, recipe, run=None):
    """The launcher from the pinned .flatpakref when it is not installed; what was added is noted for the removal."""
    run, note = _runner(manager, run), note_path(space)
    before = run(['flatpak', 'info', '--user', APP], 30).returncode == 0
    if note.exists():
        return True
    runtimes = set(run(['flatpak', 'list', '--user', '--runtime', '--columns=ref'], 60).stdout.split())
    if not before:
        done = run(['flatpak', 'install', '--user', '--noninteractive', '-y', '--from', str(Path(space) / recipe['file'])], 3600)
        if done.returncode or run(['flatpak', 'info', '--user', APP], 30).returncode:
            raise RuntimeError((done.stderr or done.stdout or 'flatpak')[-300:])
    added = sorted(set(run(['flatpak', 'list', '--user', '--runtime', '--columns=ref'], 60).stdout.split()) - runtimes)
    safe_atomic_write(note, json.dumps({'preinstalled': before, 'runtimes_added': added}).encode(), 0o644, ctx=manager.user)
    return True


def release(manager, before, run=None):
    """Once the space is gone: the launcher and the runtimes GameDeck added, never what was there before."""
    if not isinstance(before, dict) or before.get('preinstalled') is not False:
        return []
    run, removed = _runner(manager, run), []
    for ref in [APP, *[r for r in before.get('runtimes_added') or [] if isinstance(r, str) and r.count('/') == 2]]:
        if run(['flatpak', 'uninstall', '--user', '--noninteractive', '-y', *(('--delete-data',) if ref == APP else ()), ref], 600).returncode == 0:
            removed.append(ref)
    return removed


def noted(space):
    try:
        data = json.loads(safe_read_bytes(note_path(space), max_bytes=8192))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def arguments(space, recipe):
    return ['/usr/bin/flatpak', 'run', APP]


def online(fetch=None, clock=None):
    """Toons on line (public population), or None when it cannot be read now."""
    clock = clock or time.monotonic
    with _LOCK:
        if clock() - _SEEN['at'] < TTL:
            return _SEEN['count']
    try:
        from .secure_fetch import fetch_json
        raw, _ = (fetch or fetch_json)(POPULATION, headers={'Accept': 'application/json', 'User-Agent': 'GameDeck'}, timeout=5, max_bytes=65536)
        count = raw.get('totalPopulation') if isinstance(raw, dict) and type(raw.get('totalPopulation')) is int and 0 <= raw['totalPopulation'] < 1000000 else None
    except Exception:
        count = None
    with _LOCK:
        _SEEN.update(at=clock(), count=count)
    return count
