"""Safe, package-local Steam launch recipes for LinuxRuleZ releases.

Some LinuxRuleZ builds ship a README that explicitly requires a particular Windows
loader to be added as a non-Steam shortcut, exact environment launch options and a
Steam compatibility tool.  Those instructions are part of the installed payload and
must not be approximated by GameDeck's generic wrapper.

Only a deliberately narrow recipe is accepted:
* the installed game is identified as LinuxRuleZ;
* a small local README names one .exe to add as a non-Steam game;
* launch options are environment assignments followed by exactly ``%command%``;
* shell commands / substitutions are rejected.

The parser never executes README text.
"""
from __future__ import annotations

import hashlib
import os
import re
import shlex
from pathlib import Path

MAX_README_BYTES = 128 * 1024
MAX_SCAN_FILES = 12000
MAX_DEPTH = 4
MAX_READMES = 24

_TARGET_RE = re.compile(r'add\s+the\s+([A-Za-z0-9_. ()+\-]+?\.exe)\s+as\s+a\s+non[- ]steam\s+game', re.I)
_PROTON_EXPERIMENTAL_RE = re.compile(r'choose\s+(Proton\s*(?:-\s*)?Experimental)\b', re.I)
_ENV_NAME = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')
_ALLOWED_EXACT = {'WINEDLLOVERRIDES', 'SteamAppId', 'SteamGameId'}
_ALLOWED_PREFIXES = ('PROTON_', 'VKD3D_', 'DXVK_', 'WINE')


def _source_hint(game):
    values = [str((game or {}).get(k) or '') for k in
              ('origin_source', 'source', 'catalog_provider', 'catalog_source_id', 'release_group')]
    return re.sub(r'[^a-z0-9]+', '', ' '.join(values).casefold())


def _is_linuxrulez(game):
    return 'linuxrulez' in _source_hint(game)


def _safe_read(path: Path):
    try:
        if path.is_symlink() or not path.is_file():
            return ''
        size = path.stat().st_size
        if size <= 0 or size > MAX_README_BYTES:
            return ''
        data = path.read_bytes()
    except OSError:
        return ''
    for enc in ('utf-8-sig', 'utf-8', 'cp1252', 'latin-1'):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            pass
    return ''


def _readmes(root: Path):
    rows = []
    try:
        root_abs = root.resolve()
    except OSError:
        root_abs = root.absolute()
    for current, dirs, files in os.walk(root, topdown=True, followlinks=False):
        cur = Path(current)
        try:
            depth = len(cur.resolve().relative_to(root_abs).parts)
        except (OSError, ValueError):
            depth = len(cur.relative_to(root).parts) if cur != root else 0
        if depth >= MAX_DEPTH:
            dirs[:] = []
        dirs[:] = [d for d in dirs if not (cur / d).is_symlink()]
        for name in files:
            low = name.casefold()
            if not (low.startswith('readme') or low.startswith('read me')):
                continue
            p = cur / name
            text = _safe_read(p)
            if text:
                rows.append((p, text))
                if len(rows) >= MAX_READMES:
                    return rows
    return rows


def _find_named_exe(root: Path, filename: str):
    wanted = Path(filename).name.casefold()
    if not wanted.endswith('.exe'):
        return None
    count = 0
    try:
        root_abs = root.resolve()
    except OSError:
        root_abs = root.absolute()
    for current, dirs, files in os.walk(root, topdown=True, followlinks=False):
        cur = Path(current)
        try:
            depth = len(cur.resolve().relative_to(root_abs).parts)
        except (OSError, ValueError):
            depth = len(cur.relative_to(root).parts) if cur != root else 0
        if depth >= MAX_DEPTH:
            dirs[:] = []
        dirs[:] = [d for d in dirs if not (cur / d).is_symlink()]
        for name in files:
            count += 1
            if count > MAX_SCAN_FILES:
                return None
            if name.casefold() != wanted:
                continue
            p = cur / name
            try:
                resolved = p.resolve()
                if p.is_symlink() or not p.is_file() or (resolved != root_abs and root_abs not in resolved.parents):
                    continue
                return resolved
            except OSError:
                continue
    return None


def _allowed_env(name: str):
    return name in _ALLOWED_EXACT or any(name.startswith(prefix) for prefix in _ALLOWED_PREFIXES)


def sanitize_steam_launch_options(raw):
    text = ' '.join(str(raw or '').replace('\r', ' ').replace('\n', ' ').split()).strip()
    if not text or len(text) > 4096 or text.count('%command%') != 1:
        return ''
    if '`' in text or '$(' in text or '${' in text or '\x00' in text:
        return ''
    try:
        tokens = shlex.split(text, posix=True)
    except ValueError:
        return ''
    if not tokens or tokens[-1] != '%command%' or tokens.count('%command%') != 1:
        return ''
    assignments = []
    for token in tokens[:-1]:
        if '=' not in token:
            return ''
        name, value = token.split('=', 1)
        if not _ENV_NAME.fullmatch(name) or not _allowed_env(name):
            return ''
        # Re-quote values so separators from README text remain data, never shell syntax.
        assignments.append(f'{name}={shlex.quote(value)}')
    return ' '.join([*assignments, '%command%'])


def _launch_options_from_text(text):
    lines = text.splitlines()
    candidates = []
    for i, line in enumerate(lines):
        if '%command%' in line:
            candidates.append(line.strip())
        if 'paste this' in line.casefold() or 'launch options' in line.casefold():
            for nxt in lines[i + 1:i + 5]:
                if '%command%' in nxt:
                    candidates.insert(0, nxt.strip())
                    break
    for row in candidates:
        safe = sanitize_steam_launch_options(row)
        if safe:
            return safe
    return ''


def detect_linuxrulez_steam_recipe(game):
    game = game or {}
    if not _is_linuxrulez(game):
        return {'detected': False, 'reason': 'not-linuxrulez'}
    if game.get('adopted_shortcut') or game.get('adopted_external') or game.get('launch_backend') == 'steam-shortcut':
        return {'detected': False, 'reason': 'adopted-shortcut'}
    root = Path(str(game.get('install_dir') or '')).expanduser()
    if not root.is_dir() or root.is_symlink():
        return {'detected': False, 'reason': 'install-root-missing'}
    for readme, text in _readmes(root):
        target = _TARGET_RE.search(text)
        if not target:
            continue
        exe = _find_named_exe(root, target.group(1))
        if exe is None:
            continue
        options = _launch_options_from_text(text)
        if not options:
            continue
        compat = ''
        m = _PROTON_EXPERIMENTAL_RE.search(text)
        if m:
            compat = 'Proton Experimental'
        fingerprint = hashlib.sha256(
            ('\n'.join((str(readme.relative_to(root)), str(exe.relative_to(root)), options, compat))).encode('utf-8')
        ).hexdigest()
        return {
            'detected': True,
            'mode': 'steam-direct',
            'source': 'linuxrulez-readme',
            'readme': str(readme),
            'executable': str(exe),
            'start_dir': str(exe.parent),
            'launch_options': options,
            'compat_display_name': compat,
            'fingerprint': fingerprint,
        }
    return {'detected': False, 'reason': 'no-safe-steam-recipe'}


def apply_linuxrulez_steam_recipe(game, logs=None):
    recipe = detect_linuxrulez_steam_recipe(game)
    if not recipe.get('detected'):
        return dict(game or {}), recipe
    current = dict(game or {})
    patch = {
        'executable': recipe['executable'],
        'runner': 'proton',
        'steam_shortcut_recipe': recipe,
        'steam_direct_shortcut': True,
    }
    changed = any(current.get(k) != v for k, v in patch.items())
    current.update(patch)
    if changed and logs:
        try:
            logs.add('info', 'LinuxRuleZ Steam recipe · loader=%s · compat=%s · launch-options=%s' % (
                Path(recipe['executable']).name,
                recipe.get('compat_display_name') or 'Steam default',
                'validated' if recipe.get('launch_options') else 'none',
            ))
        except Exception:
            pass
    return current, recipe
