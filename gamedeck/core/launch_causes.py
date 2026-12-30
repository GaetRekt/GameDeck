"""Why a game closed at once, read from its own logs.

When a GameDeck game ends within ``QUICK`` seconds (or runs without a window), the window of the stop shows a
card « Le jeu s'est fermé tout de suite » with the probable causes found in what the game wrote:

- ``unimplemented``: Wine's « Call from … to unimplemented function shell32.dll.SHGetFolderPathW, aborting ». Seen with a GE-Proton whose DLLs had been modified: the Proton, not the game, is at fault.
- ``vcredist`` / ``dotnet``: a Visual C++ or .NET library the prefix does not have (« Library MSVCP140.dll … not found »,
  mscoree, Wine Mono).
- ``missing_dll`` / ``missing_file``: a library or a file of the game itself that is not there.
- ``anticheat``: EasyAntiCheat, BattlEye and the like, which only run under Proton when the publisher allows it.

Each cause carries an action only when GameDeck already has it: ``components`` (the game's own components, the same as
« Installer les composants requis »), ``verify`` (« Vérifier les fichiers ») or ``proton`` (the « Réessayer avec Proton »
choices of the same window). GameDeck never replaces a Proton folder that is already there (dependency_proton_publish),
so there is no « Réinstaller GE-Proton »: the card says what to do by hand instead.

The logs read: the error output of the game's Steam shortcut, kept by its launcher for the last start only
(``Runtime/stderr-<game>.log``, wrapper rule ``launch_stderr``), and the game's own launch log
(``Logs/<game>.launch.log``, launches from GameDeck's panel and component installs) when it changed during that start.
The last ``TAIL`` bytes of each, never a link; only the cause, a library or file name, is shown, never a path or a line.
Setting ``launch_diagnostic`` (on by default) off: nothing is read.
"""
from __future__ import annotations

import os
import re
import stat
from pathlib import Path

from .i18n import tr
from .safety import safe_id

QUICK = 15
TAIL = 64 * 1024
MOST = 4

_UNIMPLEMENTED = re.compile(r'unimplemented function ([A-Za-z0-9_.-]{1,64}\.dll)\.([A-Za-z0-9_@?$]{1,96})', re.I)
_LIBRARY = re.compile(r'Library ([A-Za-z0-9_.+-]{1,96}\.dll) \(which is needed by [^)]{0,400}\) not found', re.I)
_MISSING_FILE = re.compile(r"""(?:Could not find (?:a part of the path|file) ['"]([^'"]{1,300})['"]|FileNotFoundException:?[^'"\n]{0,80}['"]([^'"]{1,300})['"]|([^\s'"/\\:]{1,120}\.(?:pak|dat|bin|ini|cfg|json|xml|ucas|utoc|assets|resource|bundle)):? No such file or directory)""", re.I)
_VCREDIST = re.compile(r'^(msvcp|msvcr|vcruntime|vcomp|mfc|concrt|ucrtbase|api-ms-win-crt-)', re.I)
_DOTNET = re.compile(r'mscoree\.dll|\.NET Framework|wine-mono|Mono\.Runtime|CLR (?:error|not)|System\.IO\.FileNotFoundException: Could not load file or assembly', re.I)
_ANTICHEAT = (('EasyAntiCheat', re.compile(r'EasyAntiCheat|EAC_?Launcher|eac_server', re.I)),
              ('BattlEye', re.compile(r'BattlEye|BEService|BEClient', re.I)),
              ('nProtect GameGuard', re.compile(r'GameGuard|nProtect', re.I)),
              ('XIGNCODE', re.compile(r'XIGNCODE', re.I)),
              ('Vanguard', re.compile(r'\bvgk\.sys|Riot Vanguard', re.I)))


def enabled(cfg) -> bool:
    return not (isinstance(cfg, dict) and cfg.get('launch_diagnostic', True) is False)


def tail(path, limit=TAIL) -> str:
    """The last ``limit`` bytes of a regular file, never through a link; '' for anything else."""
    try:
        fd = os.open(str(path), os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0) | getattr(os, 'O_CLOEXEC', 0))
    except OSError:
        return ''
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            return ''
        if info.st_size > limit:
            os.lseek(fd, info.st_size - limit, os.SEEK_SET)
        return os.read(fd, limit).decode('utf-8', errors='replace')
    except OSError:
        return ''
    finally:
        os.close(fd)


def stderr_log(home, game) -> Path:
    """The error output of the last start of the game's Steam shortcut (wrapper rule ``launch_stderr``)."""
    return Path(home) / 'Games/GameDeck/Runtime' / f"stderr-{safe_id((game or {}).get('id') or 'game')[:96]}.log"


def launch_log(home, game) -> Path:
    return Path(home) / 'Games/GameDeck/Logs' / f"{safe_id((game or {}).get('id') or 'game')}.launch.log"


def session_text(home, game, started_at=0) -> str:
    """What the game wrote during its last start: its shortcut's error output, and its launch log when it changed since that
    start (not read when the start is not known)."""
    parts = [tail(stderr_log(home, game))]
    log = launch_log(home, game)
    try:
        fresh = bool(started_at) and os.lstat(log).st_mtime >= float(started_at) - 5
    except (OSError, TypeError, ValueError):
        fresh = False
    if fresh:
        parts.append(tail(log))
    return '\n'.join(part for part in parts if part)


def _ge_proton(tool) -> str:
    name = Path(str(tool or '')).name
    low = name.casefold()
    return name if low.startswith('ge-proton') or low.startswith('proton-ge') or 'proton-ge' in low else ''


def _cause(kind, text, action='', detail=''):
    return {'kind': kind, 'text': text, 'action': action, 'detail': detail[:120]}


_TOOL_LINE = re.compile(r'^gamedeck-tool: ([A-Za-z0-9._+-]{1,80})$', re.M)


def read_causes(text, tool='', components=0) -> list:
    """The probable causes in ``text``, most telling first, each kind once, ``MOST`` at most."""
    text = str(text or '')
    out, seen = [], set()

    def add(cause):
        if cause['kind'] not in seen and len(out) < MOST:
            seen.add(cause['kind'])
            out.append(cause)

    for dll, fn in _UNIMPLEMENTED.findall(text)[:1]:
        ge = _ge_proton(tool)
        said = tr(f'Proton n’a pas la fonction {fn} de {dll} : cette version de Proton ne convient pas à ce jeu, ou ses fichiers ont été modifiés.',
                  f'Proton lacks the function {fn} of {dll}: this Proton version does not suit this game, or its files were modified.')
        if ge:
            said += ' ' + tr(f'Le Catalogue ne réinstalle pas un {ge} déjà présent : supprimer son dossier « {ge} » dans compatibilitytools.d, puis installer GE-Proton depuis Catalogue › Outils, ou essayer une autre version de Proton.',
                             f'The Catalog does not reinstall a {ge} that is already there: delete its « {ge} » folder in compatibilitytools.d, then install GE-Proton from Catalog › Tools, or try another Proton version.')
        else:
            said += ' ' + tr('Essayer une autre version de Proton.', 'Try another Proton version.')
        add(_cause('unimplemented', said, 'proton', f'{dll}.{fn}'))
    for dll in _LIBRARY.findall(text):
        if _VCREDIST.match(dll):
            add(_cause('vcredist', tr(f'Une bibliothèque Visual C++ manque ({dll}).', f'A Visual C++ library is missing ({dll}).')
                       + ('' if components else ' ' + tr('Le jeu n’en fournit pas : essayer une autre version de Proton.', 'The game ships none: try another Proton version.')),
                       'components' if components else 'proton', dll))
        elif dll.casefold() == 'mscoree.dll':
            continue
        else:
            add(_cause('missing_dll', tr(f'Une bibliothèque du jeu est introuvable ({dll}).', f'A library of the game cannot be found ({dll}).'), 'verify', dll))
    if _DOTNET.search(text):
        add(_cause('dotnet', tr('Le jeu demande .NET Framework, que Wine Mono ne remplace pas toujours.', 'The game asks for .NET Framework, which Wine Mono does not always replace.')
                   + ('' if components else ' ' + tr('Essayer une autre version de Proton.', 'Try another Proton version.')),
                   'components' if components else 'proton'))
    for match in _MISSING_FILE.finditer(text):
        raw = next((group for group in match.groups() if group), '')
        name = re.split(r'[\\/]', raw.strip())[-1][:120]
        if name:
            add(_cause('missing_file', tr(f'Un fichier du jeu est introuvable ({name}).', f'A file of the game cannot be found ({name}).'), 'verify', name))
            break
    for name, pattern in _ANTICHEAT:
        if pattern.search(text):
            add(_cause('anticheat', tr(f'Ce jeu utilise {name} : sous Linux, il ne démarre que si l’éditeur l’a permis. Un autre lanceur du jeu, sans anticheat, peut marcher.',
                                       f'This game uses {name}: on Linux it only starts when the publisher allowed it. Another launcher of the game, without anticheat, may work.'), '', name))
            break
    return out


def for_game(app, game, exact=None) -> list:
    """The causes of the last start of a GameDeck game, [] when the setting is off or nothing is recognised."""
    try:
        if not isinstance(game, dict) or not enabled(app.settings.get()):
            return []
        text = session_text(app.steam.home, game, (exact or {}).get('started_at') or 0)
        if not text:
            return []
        tool = ''
        if game.get('runner') in {'proton', 'umu'} and getattr(app, 'compat', None) is not None:
            try:
                tool = app.compat.for_game(game) if game.get('runner') == 'proton' else app.compat.for_umu(game)
            except Exception:
                tool = ''
        components = 0
        if game.get('runner') in {'wine', 'proton', 'umu'}:
            from . import windows_deps
            try:
                components = len(windows_deps.detect(game.get('install_dir'), executable=game.get('executable')) or [])
            except Exception:
                components = 0
        said = _TOOL_LINE.search(text)   # The Proton the wrapper really started, written by its stderr rule
        return read_causes(text, (said.group(1) if said else '') or tool or game.get('compat_tool') or '', components)
    except Exception:
        return []


def sentence(causes) -> str:
    """The causes as one line, for a card that only has room for text (a game without a window)."""
    return ' '.join(str(c.get('text') or '') for c in causes or [] if isinstance(c, dict))


__all__ = ['MOST', 'QUICK', 'TAIL', 'enabled', 'for_game', 'launch_log', 'read_causes', 'sentence', 'session_text', 'stderr_log', 'tail']
