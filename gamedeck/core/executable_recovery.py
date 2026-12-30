"""Controller-first executable recovery for installed catalogue games.

After a crash/very short session, GameDeck can offer another safe launcher
from the *existing game directory* (.exe or package-provided shell wrapper). The operation is intentionally narrow:
- managed GameDeck installs update only the library executable and regenerate launchers;
- adopted Steam shortcuts require an explicit frontend SetShortcutExe transaction;
- StartDir and Steam launch options are never changed here;
- previous executables are retained in a small rollback history.
"""
from __future__ import annotations

import os
import re
import time
from pathlib import Path
from .i18n import tr
from .start_menu_links import tool_program

_HELPER_EXE = re.compile(
    r"(?i)^(?:unins\d*|uninstall(?:er)?|vc_?redist(?:\.x86|\.x64)?|vcredist(?:_x86|_x64)?|"
    r"dxsetup|setup|install(?:er)?|crash(?:reporter|handler)?|reportcrash|updat(?:e|er)|"
    r"easyanticheat(?:_eos)?_setup|dotnetfx|physx|ue4prereq(?:setup)?_x64)\.exe$"
)
_PRUNE_DIRS = {
    '_commonredist', 'commonredist', 'redist', 'redistributables', 'redistributable',
    'directx', 'vcredist', 'support', 'installer', 'installers', 'prerequisites',
    'prereqs', '__redist',
}
_MAX_SCAN_FILES = 20000
_MAX_DEPTH = 7
_MAX_CANDIDATES = 80
_MAX_HISTORY = 8
_NATIVE_WRAPPERS = {'start','start.sh','run','run.sh','launch','launch.sh'}


def _is_script_launcher(path):
    try:
        p=Path(path)
        if p.is_symlink() or not p.is_file() or p.stat().st_size > 2 * 1024 * 1024:
            return False
        if p.suffix.casefold() not in {'', '.sh', '.run'}:
            return False
        with p.open('rb') as fh:
            return fh.read(256).startswith(b'#!')
    except OSError:
        return False


def _game_for_catalog(app, catalog_id):
    entry = app.catalog.get(str(catalog_id or '')) if getattr(app, 'catalog', None) else None
    gid = str((entry or {}).get('installed_game_id') or '')
    game = app.library.get(gid) if gid and getattr(app, 'library', None) else None
    return entry or {}, game


def _adopted(game):
    game = game or {}
    return bool(game.get('adopted_shortcut') or game.get('adopted_external') or game.get('launch_backend') == 'steam-shortcut')


def _root(game):
    raw = str((game or {}).get('install_dir') or '').strip()
    if not raw:
        return None
    try:
        root = Path(raw).expanduser().resolve(strict=True)
    except (OSError, RuntimeError):
        return None
    if not root.is_dir():
        return None
    try:
        home = Path.home().resolve()
        if root in {Path('/').resolve(), home, home.parent.resolve()}:
            return None
    except OSError:
        pass
    return root


def _safe_launcher(root, path):
    if root is None:
        return None
    try:
        candidate = Path(str(path or '')).expanduser()
        if candidate.is_symlink():
            return None
        candidate = candidate.resolve(strict=True)
        candidate.relative_to(root)
    except (OSError, RuntimeError, ValueError):
        return None
    if not candidate.is_file():
        return None
    if candidate.suffix.casefold() == '.exe' or _is_script_launcher(candidate):
        return candidate
    return None


def _launcher_runner(path, current_runner='native'):
    return 'native' if _is_script_launcher(path) else str(current_runner or 'proton')


def _history(game):
    rows = []
    for item in ((game or {}).get('launcher_recovery_history') or []):
        if not isinstance(item, dict):
            continue
        executable = str(item.get('executable') or '').strip()
        if not executable:
            continue
        rows.append({
            'executable': executable,
            'runner': str(item.get('runner') or ''),
            'compat_tool': str(item.get('compat_tool') or ''),
            'changed_at': int(item.get('changed_at') or 0),
            'reason': str(item.get('reason') or 'manual-executable-recovery'),
        })
    return rows[-_MAX_HISTORY:]


def _append_history(game, previous, reason):
    rows = _history(game)
    previous = str(previous or '').strip()
    if previous and (not rows or rows[-1].get('executable') != previous):
        rows.append({
            'executable': previous,
            'runner': str((game or {}).get('runner') or ''),
            'compat_tool': str((game or {}).get('compat_tool') or ''),
            'changed_at': int(time.time()),
            'reason': str(reason or 'manual-executable-recovery'),
        })
    return rows[-_MAX_HISTORY:]


def executable_recovery_candidates(app, catalog_id):
    entry, game = _game_for_catalog(app, catalog_id)
    if not game:
        return {'ok': False, 'error': tr('Jeu installé introuvable', 'Installed game not found')}
    root = _root(game)
    if root is None:
        return {'ok': False, 'error': tr('Dossier d’installation invalide ou indisponible', 'Install folder invalid or unavailable')}

    current = str(game.get('executable') or '')
    title = str(entry.get('title') or game.get('title') or '')
    tokens = [x for x in re.findall(r'[a-z0-9]+', title.casefold()) if len(x) >= 3 and x not in {'the', 'and', 'for', 'with', 'game'}]
    rows = []
    seen = set()
    scanned = 0

    for base, dirs, files in os.walk(root, topdown=True, followlinks=False):
        try:
            depth = len(Path(base).resolve().relative_to(root).parts)
        except (OSError, RuntimeError, ValueError):
            dirs[:] = []
            continue
        if depth >= _MAX_DEPTH:
            dirs[:] = []
        else:
            safe_dirs = []
            for name in dirs:
                path = Path(base) / name
                if name.casefold() in _PRUNE_DIRS or path.is_symlink():
                    continue
                safe_dirs.append(name)
            dirs[:] = safe_dirs

        for name in files:
            scanned += 1
            if scanned > _MAX_SCAN_FILES:
                break
            is_exe=name.casefold().endswith('.exe')
            raw=Path(base) / name
            is_script=_is_script_launcher(raw)
            if (not is_exe and not is_script) or (is_exe and _HELPER_EXE.match(name)):
                continue
            candidate = _safe_launcher(root, raw)
            if candidate is None:
                continue
            key = str(candidate)
            if key in seen:
                continue
            seen.add(key)
            rel = str(candidate.relative_to(root)).replace('\\', '/')
            try:
                size = int(candidate.stat().st_size)
            except OSError:
                size = 0
            stem = candidate.stem.casefold()
            script = _is_script_launcher(candidate)
            low = '/' + rel.casefold()
            score = 1000 if key == current else 0
            score += sum(30 for token in tokens if token in stem)
            if '/binaries/win64/' in low or '/win64/' in low:
                score += 25
            if depth <= 1:
                score += 18
            elif depth <= 3:
                score += 8
            if size >= 50 * 1024 * 1024:
                score += 12
            elif size >= 5 * 1024 * 1024:
                score += 6
            if script and candidate.name.casefold() in _NATIVE_WRAPPERS:
                score += 180
            if tool_program(candidate.stem):   # Whole words and tools' names, not « crash » in « Crash Bandicoot »
                score -= 35
            rows.append({'path': key, 'relative': rel, 'size': size, 'score': score, 'current': key == current, 'history': False,
                         'kind': 'native-wrapper' if script else 'windows-executable',
                         'runner': 'native' if script else str(game.get('runner') or 'proton')})
        if scanned > _MAX_SCAN_FILES:
            break

    for old in reversed(_history(game)):
        candidate = _safe_launcher(root, old.get('executable'))
        if candidate is None or str(candidate) in seen:
            continue
        try:
            size = int(candidate.stat().st_size)
        except OSError:
            size = 0
        rows.append({
            'path': str(candidate),
            'relative': str(candidate.relative_to(root)).replace('\\', '/'),
            'size': size,
            'score': 900,
            'current': str(candidate) == current,
            'history': True,
            'kind': 'native-wrapper' if _is_script_launcher(candidate) else 'windows-executable',
            'runner': 'native' if _is_script_launcher(candidate) else str(old.get('runner') or game.get('runner') or 'proton'),
        })

    rows.sort(key=lambda x: (bool(x.get('current')), int(x.get('score') or 0), int(x.get('size') or 0)), reverse=True)
    return {
        'ok': True,
        'catalog_id': str(catalog_id or ''),
        'game_id': str(game.get('id') or ''),
        'title': title,
        'install_dir': str(root),
        'current_executable': current,
        'adopted': _adopted(game),
        'steam_appid': int(game.get('steam_appid') or 0),
        'scanned': scanned,
        'truncated': scanned > _MAX_SCAN_FILES,
        'candidates': rows[:_MAX_CANDIDATES],
        'history': _history(game),
    }


def set_executable_recovery(app, catalog_id, path):
    _, game = _game_for_catalog(app, catalog_id)
    if not game:
        return {'ok': False, 'error': tr('Jeu installé introuvable', 'Installed game not found')}
    root = _root(game)
    selected = _safe_launcher(root, path)
    if selected is None:
        return {'ok': False, 'error': tr('Lanceur refusé : sélectionner un .exe ou wrapper sûr situé dans le dossier du jeu', 'Launcher refused: select a safe .exe or wrapper inside the game folder')}
    previous = str(game.get('executable') or '')
    if str(selected) == previous:
        return {'ok': True, 'unchanged': True, 'executable': previous, 'adopted': _adopted(game)}

    if _adopted(game):
        # Steam owns the shortcut.  Do not mutate backend state first: the frontend
        # explicitly changes Target, rereads Steam, then refresh_adopted_shortcut() is
        # the authority. StartDir and launch options remain untouched throughout.
        return {
            'ok': True,
            'requires_steam_update': True,
            'catalog_id': str(catalog_id or ''),
            'game_id': str(game.get('id') or ''),
            'steam_appid': int(game.get('steam_appid') or 0),
            'previous_executable': previous,
            'executable': str(selected),
            'preserve_start_dir': True,
            'preserve_launch_options': True,
        }

    old_history = _history(game)
    previous_runner=str(game.get('runner') or 'native')
    selected_runner=_launcher_runner(selected, previous_runner)
    patch = {
        'launcher_recovery_history': _append_history(game, previous, 'manual-executable-recovery'),
        'executable': str(selected),
        'runner': selected_runner,
        'launcher_recovery_last_reason': 'manual-executable-recovery',
        'launcher_recovery_changed_at': int(time.time()),
    }
    merged = app.library.merge(game['id'], patch)
    if not merged.get('ok'):
        return merged
    fresh = merged.get('game') or app.library.get(game['id']) or {**game, **patch}
    try:
        app.restage(fresh)
    except Exception as exc:
        app.library.merge(game['id'], {'executable': previous, 'runner': previous_runner, 'launcher_recovery_history': old_history})
        try:
            restored = app.library.get(game['id']) or game
            app.restage(restored)
        except Exception:
            pass
        return {'ok': False, 'error': tr(f'Restage échoué, ancien exécutable restauré : {type(exc).__name__}: {exc}', f'Restage failed, former executable restored: {type(exc).__name__}: {exc}')}
    return {
        'ok': True,
        'executable': str(selected),
        'previous_executable': previous,
        'runner': selected_runner,
        'previous_runner': previous_runner,
        'adopted': False,
        'preserve_start_dir': True,
        'preserve_launch_options': True,
    }


def record_adopted_executable_recovery(app, catalog_id, previous, path):
    _, game = _game_for_catalog(app, catalog_id)
    if not game or not _adopted(game):
        return {'ok': False, 'error': tr('Le jeu n’est pas un raccourci adopté', 'The game is not an adopted shortcut')}
    root = _root(game)
    selected = _safe_launcher(root, path)
    if selected is None:
        return {'ok': False, 'error': tr('Nouveau lanceur invalide', 'Invalid new launcher')}
    # refresh_adopted_shortcut() already synchronized the actual Steam target.
    # This call only stores rollback history; it never touches StartDir/options.
    history_source = dict(game)
    history_source['executable'] = str(previous or game.get('executable') or '')
    patch = {
        'launcher_recovery_history': _append_history(history_source, previous, 'manual-adopted-executable-recovery'),
        'launcher_recovery_last_reason': 'manual-adopted-executable-recovery',
        'launcher_recovery_changed_at': int(time.time()),
    }
    merged = app.library.merge(game['id'], patch)
    if not merged.get('ok'):
        return merged
    return {
        'ok': True,
        'executable': str(selected),
        'previous_executable': str(previous or ''),
        'adopted': True,
        'preserve_start_dir': True,
        'preserve_launch_options': True,
    }


def rollback_executable_recovery(app, catalog_id):
    _, game = _game_for_catalog(app, catalog_id)
    if not game:
        return {'ok': False, 'error': tr('Jeu installé introuvable', 'Installed game not found')}
    root = _root(game)
    history = _history(game)
    while history:
        item = history.pop()
        target = _safe_launcher(root, item.get('executable'))
        if target is None:
            continue
        current = str(game.get('executable') or '')
        if _adopted(game):
            return {
                'ok': True,
                'requires_steam_update': True,
                'rollback': True,
                'catalog_id': str(catalog_id or ''),
                'game_id': str(game.get('id') or ''),
                'steam_appid': int(game.get('steam_appid') or 0),
                'previous_executable': current,
                'executable': str(target),
                'remaining_history': history,
                'preserve_start_dir': True,
                'preserve_launch_options': True,
            }

        old_history = _history(game)
        restore_runner=str(item.get('runner') or _launcher_runner(target, game.get('runner') or 'native'))
        restore_compat=str(item.get('compat_tool') or '')
        merged = app.library.merge(game['id'], {
            'executable': str(target),
            'runner': restore_runner,
            'compat_tool': restore_compat,
            'launcher_recovery_history': history,
            'launcher_recovery_last_reason': 'rollback-executable-recovery',
            'launcher_recovery_changed_at': int(time.time()),
        })
        if not merged.get('ok'):
            return merged
        fresh = merged.get('game') or app.library.get(game['id']) or game
        try:
            app.restage(fresh)
        except Exception as exc:
            app.library.merge(game['id'], {'executable': current, 'runner': str(game.get('runner') or 'native'), 'compat_tool': str(game.get('compat_tool') or ''), 'launcher_recovery_history': old_history})
            return {'ok': False, 'error': tr(f'Rollback restage échoué : {type(exc).__name__}: {exc}', f'Restage rollback failed: {type(exc).__name__}: {exc}')}
        return {'ok': True, 'rollback': True, 'executable': str(target), 'previous_executable': current, 'runner': restore_runner, 'adopted': False}
    return {'ok': False, 'error': tr('Aucun ancien exécutable valide à restaurer', 'No valid former executable to restore')}
