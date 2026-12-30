"""Ludusavi's own command, run as the console's user, and what it knows.

- ``preview``: what a copy of some games would hold now (``backup --preview --api``: nothing is written);
- ``backup``: a copy now, for « Copier puis désinstaller » (``backup --force --api``);
- ``manifest_names``: the games Ludusavi's manifest knows (its top-level keys, read from ``manifest.yaml`` beside its
  configuration, kept while the file does not change): a game it knows has a saves folder it looks in.

Ludusavi's Flatpak (user or system) or a native ``ludusavi``; without either, ``command`` is None and the saves are
« indisponibles » — never an error in the way of an uninstall. The command never runs under a game (the callers ask)."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
from pathlib import Path

APP = 'com.github.mtkennerly.ludusavi'
FLATPAK = '/usr/bin/flatpak'
_NAMES = {'key': None, 'names': frozenset()}
_LOCK = threading.Lock()


def command(home, exists=os.path.exists, which=shutil.which) -> list | None:
    """The argv that starts Ludusavi's command line, or None without Ludusavi."""
    places = ('/var/lib/flatpak/app/' + APP, str(Path(home) / '.local/share/flatpak/app' / APP))
    if exists(FLATPAK) and any(exists(p) for p in places):
        return [FLATPAK, 'run', '--command=ludusavi', APP]
    for path in (str(Path(home) / '.local/bin/ludusavi'), which('ludusavi') or ''):
        if path and exists(path):
            return [path]
    return None


def _run(argv, timeout):
    from .user_context import run_user
    try:
        done = run_user(argv, capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)
    except Exception as exc:   # OSError, TimeoutExpired, a user that cannot be reached
        return -1, '', type(exc).__name__
    return done.returncode, done.stdout or '', done.stderr or ''


def _games(out) -> tuple[dict, list]:
    """``({name: {'files': n, 'bytes': n, 'change': str, 'ignored': bool}}, unknown names)`` of Ludusavi's API answer."""
    try:
        data = json.loads(out)
    except (TypeError, ValueError):
        return {}, []
    if not isinstance(data, dict):
        return {}, []
    games = {}
    for name, game in (data.get('games') or {}).items():
        game = game if isinstance(game, dict) else {}
        files = game.get('files') if isinstance(game.get('files'), dict) else {}
        size = sum(int(f.get('bytes') or 0) for f in files.values() if isinstance(f, dict))
        games[str(name)] = {'files': len(files) + len(game.get('registry') or {}), 'bytes': size,
                            'change': str(game.get('change') or ''), 'ignored': game.get('decision') == 'Ignored'}
    errors = data.get('errors') if isinstance(data.get('errors'), dict) else {}
    unknown = [str(n) for n in errors.get('unknownGames') or [] if isinstance(n, str)]
    return games, unknown


def _ask(home, verb, names, timeout, run):
    argv, run = command(home), run or _run
    names = [n for n in dict.fromkeys(str(n).strip() for n in names) if n]
    if argv is None:
        return None
    if not names:
        return {}
    for _ in range(2):   # a name Ludusavi does not know stops the whole command: asked once more without it
        code, out, _err = run([*argv, 'backup', *verb, '--api', *names], timeout)
        games, unknown = _games(out) if out.strip() else ({}, [])
        if unknown and set(unknown) & set(names):
            names = [n for n in names if n not in unknown]
            if not names:
                return {}
            continue
        if code not in (0, 1) and not games:   # 1: « some games failed », the others are said
            return {'error': f'ludusavi {code}'}
        return {'games': games}
    return {'games': {}}


def preview(home, names, timeout=180, run=None) -> dict | None:
    """``{'games': {name: …}}`` of what Ludusavi would copy now, ``{'error'}``, or None without Ludusavi."""
    return _ask(home, ('--preview',), names, timeout, run)


def backup(home, names, timeout=900, run=None) -> dict | None:
    """A copy now of these games' saves, in Ludusavi's own backup folder (as its exit copy does)."""
    return _ask(home, ('--force',), names, timeout, run)


def manifest_names(config) -> frozenset:
    """The games of Ludusavi's manifest (beside ``config``); empty when it cannot be read."""
    path = Path(config).with_name('manifest.yaml') if config else None
    try:
        stat = path.stat() if path else None
    except OSError:
        stat = None
    if stat is None:
        return frozenset()
    key = (str(path), stat.st_mtime_ns, stat.st_size)
    with _LOCK:
        if _NAMES['key'] == key:
            return _NAMES['names']
    from .ludusavi_bridge import _scalar
    names = set()
    try:
        with open(path, encoding='utf-8', errors='replace') as stream:
            for line in stream:
                if line[:1] not in (' ', '\t', '#', '-', '\n', '\r', '') and line.rstrip().endswith(':'):
                    names.add(_scalar(line.rstrip()[:-1]))
    except OSError:
        return frozenset()
    with _LOCK:
        _NAMES.update(key=key, names=frozenset(names))
    return _NAMES['names']
