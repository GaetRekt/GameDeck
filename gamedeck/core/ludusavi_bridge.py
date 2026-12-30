"""The saves of GameDeck's games, visible to Ludusavi — an idea taken from freedeckCY, which keeps its
saves in Ludusavi's format. Ludusavi (and the Decky Ludusavi plugin, which drives it) only looks where its configuration
says: Steam, Heroic… GameDeck's games run in prefixes of their own, so Ludusavi never saw them.

What GameDeck writes into Ludusavi's ``config.yaml``, and nothing else:
- one root ``store: otherWine`` per Wine prefix of an installed GameDeck game: Ludusavi then finds the saves of every
  game of its manifest inside it, by the game's title;
- one ``customGames`` entry per game whose saves folder is set in GameDeck (Gérer › Sauvegardes), with
  ``integration: extend`` so that a game of the manifest keeps its own paths too.

Decky's Python has no YAML module: the file is not parsed as a whole. Only the two top-level sections ``roots`` and
``customGames`` are cut out, their items kept as they are written, GameDeck's own items (known by the state file
GameDeck keeps beside its settings) replaced, and everything else of the file left byte for byte. A structure that is
not the one Ludusavi writes (a section missing, a flow list with items, an unexpected line) is refused and said: the file
is never touched then. The file is copied once, before GameDeck's first change. Nothing happens without Ludusavi.

A root is ``store: other`` too (the folder that
holds the games' install folders: Ludusavi then reads ``<base>`` in it), a game's entry carries its ``installDir`` and
``winePrefix`` (Ludusavi 0.24 and later), and an entry may be an ``alias`` — « Call of Duty 2 · Plutonium », the name
Steam gives the launcher's shortcut, is Ludusavi's « Call of Duty 2 »."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from .user_context import safe_write_text

CONFIG_PLACES = ('.var/app/com.github.mtkennerly.ludusavi/config/ludusavi/config.yaml', '.config/ludusavi/config.yaml')
SECTIONS = ('roots', 'customGames')
_TOP = re.compile(r'^([A-Za-z_][A-Za-z0-9_]*):(.*)$')
_ITEM = re.compile(r'^(\s+)- ?(.*)$')


class Unrecognised(ValueError):
    """Ludusavi's file is not in the shape GameDeck knows: nothing is written."""


def find_config(home) -> Path | None:
    """Ludusavi's configuration in ``home`` (Flatpak first, then a native install), or None without Ludusavi."""
    for place in CONFIG_PLACES:
        path = Path(home) / place
        if path.is_file():
            return path
    return None


def _scalar(text: str) -> str:
    text = text.strip()
    if len(text) >= 2 and text[0] == text[-1] == "'":
        return text[1:-1].replace("''", "'")
    if len(text) >= 2 and text[0] == text[-1] == '"':
        return json.loads(text) if '\\' in text else text[1:-1]
    return text.split(' #', 1)[0].strip()


def _quote(value: str) -> str:
    return json.dumps(str(value), ensure_ascii=False)


def _sections(lines: list[str]) -> dict:
    """``{name: (start, end, value)}`` of the top-level keys: the key's line, the line after the section, the text after
    the colon."""
    tops = [(i, m.group(1), m.group(2)) for i, line in enumerate(lines) for m in [_TOP.match(line.rstrip('\n'))] if m]
    out = {}
    for n, (i, key, value) in enumerate(tops):
        end = tops[n + 1][0] if n + 1 < len(tops) else len(lines)
        if key in out:
            raise Unrecognised(f'{key} twice')
        out[key] = (i, end, value.strip())
    return out


def _items(body: list[str], key: str) -> tuple[list[list[str]], str]:
    """The items of a block list, each a list of lines as written, and the indentation of their dash."""
    items, dash = [], ''
    for line in body:
        bare = line.rstrip('\n')
        if not bare.strip() or bare.lstrip().startswith('#'):
            if items:
                items[-1].append(line)
            continue
        m = _ITEM.match(bare)
        if m and (not dash or m.group(1) == dash):
            dash = m.group(1)
            items.append([line])
        elif items and dash and len(bare) - len(bare.lstrip()) > len(dash):
            items[-1].append(line)
        else:
            raise Unrecognised(f'{key}: unexpected line')
    return items, dash or '  '


def _fields(item: list[str]) -> dict:
    """The scalar keys of an item at its first level (``- store: steam`` / ``path: …``)."""
    first = item[0].rstrip('\n')
    dash = len(first) - len(first.lstrip())
    level = dash + 2
    out = {}
    for n, line in enumerate(item):
        bare = line.rstrip('\n')
        if n == 0:
            bare = ' ' * level + bare.lstrip()[2:].lstrip() if bare.lstrip().startswith('- ') else bare
        if len(bare) - len(bare.lstrip()) != level or ':' not in bare:
            continue
        key, _, value = bare.strip().partition(':')
        if value.strip():
            out[key.strip()] = _scalar(value)
    return out


ROOT_STORES = ('otherWine', 'other')


def root_of(root) -> tuple[str, str]:
    """``(store, path)`` of a root given as a path (a Wine prefix) or as ``(store, path)``."""
    return (str(root[0]), str(root[1])) if isinstance(root, (tuple, list)) else ('otherWine', str(root))


def _root_item(root, dash: str) -> list[str]:
    store, path = root_of(root)
    return [f'{dash}- store: {store}\n', f'{dash}  path: {_quote(path)}\n']


def _list(key: str, values, dash: str) -> list[str]:
    values = [str(v) for v in values or [] if str(v).strip()]
    return [f'{dash}  {key}: []\n'] if not values else [f'{dash}  {key}:\n'] + [f'{dash}    - {_quote(v)}\n' for v in values]


def _game_item(name: str, spec, dash: str) -> list[str]:
    """A game (``spec``: its save folders, or ``{'files', 'installDir', 'winePrefix'}``), or an alias (``{'alias': …}``)."""
    spec = spec if isinstance(spec, dict) else {'files': spec}
    if spec.get('alias'):
        return [f'{dash}- name: {_quote(name)}\n', f'{dash}  alias: {_quote(spec["alias"])}\n']
    lines = [f'{dash}- name: {_quote(name)}\n', f'{dash}  integration: extend\n'] + _list('files', spec.get('files'), dash)
    for key in ('installDir', 'winePrefix'):
        if spec.get(key):
            lines += _list(key, spec[key], dash)
    return lines + [f'{dash}  registry: []\n']


def edit(text: str, roots: list[str], games: dict, previous: dict) -> tuple[str, list[str], list[str]]:
    """Ludusavi's ``text`` with GameDeck's ``roots`` (prefix paths) and ``games`` (``{title: [save folders]}``) in place
    of what GameDeck wrote before (``previous``: ``{'roots': [...], 'custom': [...]}``), and the roots and game names
    GameDeck really added: one already there by someone else's hand stays theirs. Raises Unrecognised."""
    lines = text.splitlines(keepends=True)
    if lines and not lines[-1].endswith('\n'):
        lines[-1] += '\n'
    sections = _sections(lines)
    for key in SECTIONS:
        if key not in sections:
            raise Unrecognised(f'{key} missing')
    mine_roots, mine_games = set(previous.get('roots') or []), set(previous.get('custom') or [])
    out, cursor, written = [], 0, {'roots': [], 'customGames': []}
    for key in sorted(SECTIONS, key=lambda k: sections[k][0]):
        start, end, value = sections[key]
        body = lines[start + 1:end]
        if value == '[]':
            if any(line.strip() and not line.lstrip().startswith('#') for line in body):
                raise Unrecognised(f'{key}: flow list followed by lines')
            items, dash, tail = [], '  ', body
        elif value == '':
            trail = len(body)
            while trail and not body[trail - 1].strip():
                trail -= 1
            items, dash = _items(body[:trail], key)
            tail = body[trail:]
        else:
            raise Unrecognised(f'{key}: inline value')
        kept = []
        for item in items:
            f = _fields(item)
            ours = (f.get('store') in ROOT_STORES and f.get('path') in mine_roots) if key == 'roots' else f.get('name') in mine_games
            if not ours:
                kept.append(item)
        added = ([_root_item(p, dash) for p in roots] if key == 'roots'
                 else [_game_item(name, files, dash) for name, files in sorted(games.items())])
        others = {(_fields(i).get('path') if key == 'roots' else _fields(i).get('name')) for i in kept}
        keys = [root_of(r)[1] for r in roots] if key == 'roots' else sorted(games)
        written[key] = [k for k in keys if k not in others]
        added = [a for a, k in zip(added, keys) if k not in others]
        block = [line for item in kept + added for line in item]
        out += lines[cursor:start]
        out += [f'{key}: []\n'] if not block else [f'{key}:\n'] + block
        out += tail
        cursor = end
    out += lines[cursor:]
    return ''.join(out), written['roots'], written['customGames']


def _clean(spec):
    if not isinstance(spec, dict):
        return sorted({str(f) for f in spec if str(f).strip()})
    if spec.get('alias'):
        return {'alias': str(spec['alias'])}
    return {k: sorted({str(f) for f in spec.get(k) or [] if str(f).strip()}) for k in ('files', 'installDir', 'winePrefix') if spec.get(k)}


def sync(home, state_path, roots: list, games: dict, *, now=time.time, write=safe_write_text) -> dict:
    """Brings Ludusavi's configuration to ``roots`` and ``games``; keeps in ``state_path`` what GameDeck wrote.
    Returns ``{'ok', 'changed', 'config', 'roots', 'games', 'error'}``; ``ok`` False only for a refused file."""
    config = find_config(home)
    if config is None:
        return {'ok': True, 'changed': False, 'config': '', 'absent': True, 'roots': 0, 'games': 0}
    state_path = Path(state_path)
    try:
        state = json.loads(state_path.read_text(encoding='utf-8'))
        state = state if isinstance(state, dict) else {}
    except (OSError, ValueError):
        state = {}
    previous = state if state.get('config') == str(config) else {}
    roots = sorted({root_of(r) for r in roots if root_of(r)[1].strip()}, key=lambda r: (r[1], r[0]))
    roots = [r[1] if r[0] == 'otherWine' else r for r in roots]
    games = {str(k): c for k, v in (games or {}).items() for c in [_clean(v or [])] if str(k).strip() and c}
    try:
        text = config.read_text(encoding='utf-8')
        new, mine_roots, mine_games = edit(text, roots, games, previous)
    except (OSError, UnicodeDecodeError) as exc:
        return {'ok': False, 'changed': False, 'config': str(config), 'error': type(exc).__name__}
    except Unrecognised as exc:
        return {'ok': False, 'changed': False, 'config': str(config), 'error': f'unrecognised: {exc}'}
    changed = new != text
    if changed:
        mode = config.stat().st_mode & 0o777
        if not state.get('backup'):
            backup = config.with_name(f'{config.name}.gamedeck-{time.strftime("%Y%m%d-%H%M%S", time.localtime(now()))}.bak')
            write(backup, text, mode)
            state['backup'] = str(backup)
        write(config, new, mode)
    state.update({'config': str(config), 'roots': mine_roots, 'custom': mine_games})
    write(state_path, json.dumps(state, ensure_ascii=False, indent=1), 0o600)
    return {'ok': True, 'changed': changed, 'config': str(config), 'roots': len(mine_roots), 'games': len(mine_games)}
