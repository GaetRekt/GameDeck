"""What GameDeck hands to Ludusavi (core/ludusavi_bridge.py), and when — after an install or an
uninstall (the catalogue's install-state hook), at the end of a game session, and when the setting « Sauvegardes visibles
par Ludusavi » changes. Always in the background, one sync at a time, never an error shown for a missing Ludusavi.

Ludusavi saved two of the nineteen games of a console. What it lacked:
- the prefix Steam runs a shortcut in when Steam's own Proton starts it (``compatdata/<the shortcut's id>/pfx``);
- the game's install folder, where many games keep their saves (``<base>`` in Ludusavi's manifest): its parent becomes a
  root ``store: other`` and its own name the game's ``installDir``;
- the game under the catalogue's title (Ludusavi's name for it: « Mini Metro », not « Mini Metro (56 build 85615) »);
- the name of the launcher's shortcut (« Call of Duty 2 · Plutonium »), which Ludusavi did not know (``unknownGames``):
  an alias of the game.
The result of the last sync is kept (``last``) for the saves' check of the notifier (``saves_health``)."""
import os
import re
import threading
import time
from pathlib import Path

from ..core import steam_emu_saves
from ..core.safety import safe_id

_LOCK = threading.Lock()
_QUEUE_LOCK, _QUEUED = threading.Lock(), set()
PREFIX_RUNNERS = ('wine', 'umu', 'proton')
STEAM_PLACES = ('.local/share/Steam', '.steam/steam')
last = {}


def wine_prefix(game, home):
    """The Wine prefix a GameDeck game runs in (launch_runtime.prefix_dir), the folder that holds ``drive_c``."""
    runner = str(game.get('runner') or '')
    if runner not in PREFIX_RUNNERS:
        return None
    base = Path(game['prefix']) if game.get('prefix') else Path(home) / 'Games/GameDeck/Prefixes' / safe_id(game.get('id', 'game')) / runner
    if runner == 'proton' or ((base / 'pfx' / 'drive_c').is_dir() and not (base / 'drive_c').is_dir()):
        return base / 'pfx'
    return base


def steam_prefix(app_id, home):
    """The prefix Steam made for a shortcut it started with its own Proton, when there is one."""
    try:
        app_id = int(app_id or 0)
    except (TypeError, ValueError):
        return None
    if not 0x80000000 <= app_id <= 0xffffffff:
        return None
    for place in STEAM_PLACES:
        pfx = Path(home) / place / 'steamapps/compatdata' / str(app_id) / 'pfx'
        if (pfx / 'drive_c').is_dir():
            return Path(os.path.realpath(pfx))
    return None


_SHORTCUT_IN_ID = re.compile(r'(?:^|-)steam-(\d{10})$')


def shortcut_numbers(game, row=None):
    """Every Steam shortcut number a GameDeck game is known by — the one GameDeck wrote
    (``steam_appid``), the catalogue's, and the one of a shortcut GameDeck adopted (``adopted-steam-<n>``): 007 First Light
    ran from the adopted shortcut 3626785983 (its prefix ``compatdata/3626785983/pfx``) while its line still said 3836137817."""
    out = []
    for value in ((game or {}).get('steam_appid'), (row or {}).get('steam_appid'),
                  *(_SHORTCUT_IN_ID.findall(str((game or {}).get('id') or '')))):
        try:
            n = int(value or 0)
        except (TypeError, ValueError):
            continue
        if 0x80000000 <= n <= 0xffffffff and n not in out:
            out.append(n)
    return out


def _catalog_row(app, cid):
    try:
        return app.catalog.get(cid) if cid and getattr(app, 'catalog', None) is not None else None
    except Exception:
        return None


def _launcher_names(app, state=None):
    """``{game id: [launcher name]}`` of the community launchers (Plutonium, CB Launcher) a game is played through."""
    from ..core.community_profiles import profile_by_id
    from .ludusavi_community import _state
    out = {}
    for saved in (_state(app) if state is None else state).values():
        profile = profile_by_id(saved.get('launcher_id')) if isinstance(saved, dict) and not saved.get('standalone') else None
        if profile and saved.get('game_id'):
            out.setdefault(str(saved['game_id']), []).append(profile['name'])
    return out


def wanted(app):
    """``(roots, games)``: the prefixes and install folders of the installed GameDeck games, and their entries
    (``{name: {'files', 'installDir', 'winePrefix'}}`` or ``{name: {'alias': name}}``)."""
    from . import ludusavi_community as community
    roots, games, home = [], {}, Path(app.home)
    state = community._state(app)
    launchers, pairs = _launcher_names(app, state), community.launchers(state)
    for game in app.library.list() or []:
        if not isinstance(game, dict) or game.get('steam_native_link'):
            continue
        cid = game.get('catalog_id')
        row = _catalog_row(app, cid) or {}
        own = str(game.get('title') or '').strip()
        title = str(row.get('title') or own).strip()
        numbers = shortcut_numbers(game, row)
        prefixes = []
        for p in (wine_prefix(game, home), *(steam_prefix(n, home) for n in numbers)):   # Each shortcut's prefix
            if p is not None and p not in prefixes:
                prefixes.append(p)
        for prefix in prefixes:
            if str(prefix) not in roots:
                roots.append(str(prefix))
        if not title:
            continue
        spec = games.setdefault(title, {})
        if prefixes:
            spec.setdefault('winePrefix', []).extend(str(p) for p in prefixes)
        folder = Path(str(game.get('install_dir') or '')) if game.get('install_dir') else None
        if folder is not None and folder.is_absolute() and folder.parent not in (home, Path('/')) and folder.name:
            if ('other', str(folder.parent)) not in roots:
                roots.append(('other', str(folder.parent)))
            spec.setdefault('installDir', []).append(folder.name)
        if cid:
            try:
                save = str(app.extras.config(cid).get('save_path') or '').strip()
            except Exception:
                save = ''
            if save:
                spec.setdefault('files', []).append(save)
        found = community.players(app, game, title, row, pairs.get(str(game.get('id') or ''), []))   # CB's and Plutonium's profiles
        if found:
            spec.setdefault('files', []).extend(found)
        if folder is not None and folder.is_absolute():   # A Steam emulator's saves (GSE, Goldberg, EMPRESS…)
            emulated = [f for f in steam_emu_saves.save_files(folder, numbers) if f not in spec.get('files', [])]
            if emulated:
                spec.setdefault('files', []).extend(emulated)
        for name in {own, *(f'{own} · {n}' for n in launchers.get(str(game.get('id') or ''), []))} - {title, ''}:
            games.setdefault(name, {'alias': title})
    for name, spec in community.standalone(app, state).items():   # The standalone clients, under their shortcut's name
        games.setdefault(name, {}).setdefault('files', []).extend(spec['files'])
    return roots, {k: v for k, v in games.items() if v}


def run(app):
    """One sync now (in the caller's thread); without the setting, GameDeck's entries are taken out."""
    from ..core.ludusavi_bridge import sync
    on = app.settings.get().get('saves_ludusavi', True) is not False
    roots, games = wanted(app) if on else ([], {})
    with _LOCK:
        result = sync(app.home, Path(app.settings_dir) / 'ludusavi-bridge.json', roots, games)
    last.clear(); last.update(result)
    if not result.get('ok'):
        app.logs.add('warning', f"Ludusavi : configuration non modifiée ({result.get('error')})")
    elif result.get('changed'):
        app.logs.add('info', f"Ludusavi : {result.get('roots')} dossier(s) et {result.get('games')} jeu(x) de GameDeck")
    return result


def soon(app, delay=0.0):
    """A sync in the background, never raising (install hook, end of session, setting changed: a community
    client placed or removed). Calls that come while one waits make one sync (an association is saved several times)."""
    key = id(app)
    with _QUEUE_LOCK:
        if key in _QUEUED:
            return
        _QUEUED.add(key)

    def go():
        if delay:
            time.sleep(delay)
        with _QUEUE_LOCK:
            _QUEUED.discard(key)
        try:
            run(app)
        except Exception as exc:
            last.clear(); last.update({'ok': False, 'error': type(exc).__name__})
            try:
                app.logs.add('warning', f'Ludusavi : synchronisation impossible ({type(exc).__name__})')
            except Exception:
                pass
    threading.Thread(target=go, name='gamedeck-ludusavi', daemon=True).start()


def follow_associations(app, store):
    """Ludusavi follows the community clients — each save of the associations asks a sync, a few seconds later."""
    if hasattr(store, 'after_save'):
        store.after_save = lambda: soon(app, 3.0)
