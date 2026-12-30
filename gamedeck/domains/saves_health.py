"""Saves that are not copied are said.

Two games of nineteen had a copy on a console, and nothing said so: « Copier à la fin de chaque partie » needs a saves
folder per game (none was set), and Ludusavi only copies what its configuration finds. This reads, without writing:
- the copies GameDeck made itself (core/save_sync, one folder per catalogue game);
- the copies Ludusavi made, from its own backup folder (``backup: path:`` of its configuration; each game's folder holds
  a ``mapping.yaml`` that names the game);
and gives, for one game, the date of its latest copy (the uninstall confirmation says it), and for the notifier the
problems to say once: Ludusavi's file refused, installed games with no copy anywhere."""
import re
from pathlib import Path

_BACKUP = re.compile(r'^backup:\s*\n\s+path:\s*(.+)$', re.M)


def ludusavi_copies(home) -> dict:
    """``{game name: time of its latest copy}`` in Ludusavi's backup folder; {} without Ludusavi or copies."""
    from ..core.ludusavi_bridge import _scalar, find_config
    config = find_config(home)
    try:
        m = _BACKUP.search(config.read_text(encoding='utf-8')) if config else None
    except (OSError, UnicodeDecodeError):
        m = None
    root = Path(_scalar(m.group(1))).expanduser() if m else None
    out = {}
    try:
        folders = [d for d in root.iterdir() if d.is_dir()] if root and root.is_dir() else []
    except OSError:
        folders = []
    for folder in folders[:2000]:
        try:
            line = next((x for x in (folder / 'mapping.yaml').read_text(encoding='utf-8').splitlines()[:6] if x.startswith('name:')), '')
            name, at = _scalar(line[5:]), max((p.stat().st_mtime for p in folder.iterdir()), default=folder.stat().st_mtime)
        except (OSError, UnicodeDecodeError):
            continue
        if name:
            out[name] = max(out.get(name, 0), int(at))
    return out


def gamedeck_copy(app, catalog_id) -> int:
    try:
        return max((int(r.get('created_at') or 0) for r in app.save_sync.list(catalog_id)), default=0) if catalog_id else 0
    except Exception:
        return 0


def last_copy(app, catalog_id, names, ludusavi=None) -> dict:
    """The latest copy of one game's saves: ``{'at': time or 0, 'by': 'gamedeck' | 'ludusavi' | ''}``."""
    copies = ludusavi_copies(app.home) if ludusavi is None else ludusavi
    lud = max((copies.get(n, 0) for n in names if n), default=0)
    own = gamedeck_copy(app, catalog_id)
    at = max(own, lud)
    return {'at': at, 'by': '' if not at else 'gamedeck' if own >= lud else 'ludusavi'}


def _running(app) -> bool:
    try:
        return bool(getattr(app, '_active_apps', None))
    except Exception:
        return False


def _items(app, only=None):
    """``[{'title', 'names', 'cid'}]``: the installed GameDeck games (Steam's own aside) and the standalone clients."""
    items = []
    for game in app.library.list() or []:
        if not isinstance(game, dict) or game.get('steam_native_link'):
            continue
        cid = game.get('catalog_id')
        row = (app.catalog.get(cid) if cid else None) or {}
        title = str(row.get('title') or game.get('title') or '').strip()
        if title and (only is None or only == cid):
            items.append({'title': title, 'names': {title, str(game.get('title') or '')} - {''}, 'cid': cid or ''})
    if only is None:
        from .ludusavi_community import standalone
        try:
            items += [{'title': name, 'names': {name}, 'cid': ''} for name in standalone(app)]
        except Exception:
            pass
    return items


def states(app, only=None) -> dict:
    """``{title: {'state', 'at', 'by', 'files'}}`` of each installed game.
    ``state``: 'copied' (a copy holds its saves as they are), 'changed' (a copy, older than its saves), 'pending' (saves
    found, never copied), 'no-save' (Ludusavi knows where to look: nothing there yet), 'not-covered' (Ludusavi has no
    folder to look in), 'unavailable' (no Ludusavi), 'later' (a game runs: Ludusavi is not asked now)."""
    from ..core import ludusavi_cli as cli
    from ..core.ludusavi_bridge import find_config
    from .ludusavi_sync import wanted
    try:
        specs = wanted(app)[1]
    except Exception:
        specs = {}
    items, config = _items(app, only), find_config(app.home)
    present = config is not None and cli.command(app.home) is not None
    known = cli.manifest_names(config) if present else frozenset()
    later = present and _running(app)
    seen = cli.preview(app.home, [i['title'] for i in items]) if present and not later and items else None
    found = (seen or {}).get('games') or {}
    copies, out = ludusavi_copies(app.home), {}
    for item in items:
        copy = last_copy(app, item['cid'], item['names'], copies)
        spec = specs.get(item['title']) or {}
        covered = item['title'] in known or bool(spec.get('files')) or any(n in known for n in item['names'])
        game = found.get(item['title']) or {}
        if not present:
            state = 'copied' if copy['at'] else 'unavailable'
        elif later or seen is None or 'error' in (seen or {}):
            state = 'copied' if copy['at'] else 'later'
        elif game.get('files'):
            # Ludusavi's own word first, as ConsoleDeck's page Stockage reads it (`change`: Same, Different, New) —
            # a copy kept under another folder name than GameDeck's title is still a copy; New alone is « never copied ».
            change = game.get('change')
            state = 'copied' if change == 'Same' else 'changed' if change == 'Different' or copy['at'] else 'pending'
        else:
            state = 'copied' if copy['at'] else ('no-save' if covered else 'not-covered')
        out[item['title']] = {**copy, 'state': state, 'files': int(game.get('files') or 0)}
    return out


def health(app) -> dict:
    """``{'ok', 'problems': [{'key', 'count', 'titles'}]}``: what the notifier says, once per problem. The games
    whose saves were found and never copied (``no-copy``) apart from those Ludusavi has no folder for (``not-covered``);
    a game without a save yet is no problem; without Ludusavi, ``ludusavi-missing``."""
    from .ludusavi_sync import last
    problems = []
    if last and not last.get('ok') and not last.get('absent'):
        problems.append({'key': 'ludusavi-refused', 'count': 1, 'titles': []})
    found = states(app)
    if any(v['state'] == 'later' for v in found.values()):
        return {'ok': True, 'problems': problems, 'later': True}
    for key, wanted in (('no-copy', 'pending'), ('not-covered', 'not-covered'), ('ludusavi-missing', 'unavailable')):
        titles = sorted(t for t, v in found.items() if v['state'] == wanted)
        if titles:
            problems.append({'key': key, 'count': len(titles), 'titles': titles[:40]})
    return {'ok': True, 'problems': problems}


def copy_now(app, catalog_id) -> dict:
    """« Copier puis désinstaller »: a copy of one game's saves now — Ludusavi's (its configuration brought up to date
    first) and GameDeck's own when a saves folder is set. ``ok`` only when a copy holds its saves afterwards."""
    from ..core import ludusavi_cli as cli
    from .ludusavi_sync import run
    if _running(app):
        return {'ok': False, 'error': 'running'}
    entry = app.catalog.get(catalog_id) or {}
    game = app.library.get(entry.get('installed_game_id')) if entry.get('installed_game_id') else None
    names = [n for n in dict.fromkeys((str(entry.get('title') or ''), str((game or {}).get('title') or ''))) if n]
    done, by, files = False, [], 0
    try:
        if app.save_sync.status(catalog_id).get('configured'):
            own = app.save_sync.backup(catalog_id, reason='avant désinstallation', force=True)
            if own.get('ok'):
                done = True; by.append('gamedeck')
    except Exception:
        pass
    try:
        run(app)
    except Exception:
        pass
    result = cli.backup(app.home, names[:1]) if names else {}
    if result is None and not done:
        return {'ok': False, 'error': 'unavailable'}
    if result and 'error' in result and not done:
        return {'ok': False, 'error': result['error']}
    for game_copy in ((result or {}).get('games') or {}).values():
        files += int(game_copy.get('files') or 0)
    if files:
        done = True; by.append('ludusavi')
    return {'ok': done, 'by': by, 'files': files, **({} if done else {'error': 'nothing'})}
