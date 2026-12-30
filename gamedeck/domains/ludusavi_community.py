"""The saves of the community clients, given to Ludusavi.

Ludusavi copied 3 games of 39: the standalone clients (Unreal Tournament and UT2004 by OldUnreal, Toontown Rewritten,
OpenRA, Odamex, CnCNet) were not in its configuration at all, and the profiles CB Launcher and Plutonium keep in their
private prefixes (``players/``) were in no folder it reads.

- A standalone client placed in its space is a game of its own for Ludusavi, under the name of its Steam shortcut
  (« Unreal Tournament 2004 · OldUnreal », the name Decky Ludusavi copies at the end of a session), with the files of
  this table: its settings and its saves, never its game data. Toontown Rewritten keeps its toons on its servers: only
  the launcher's settings are local.
- A game associated with CB Launcher or Plutonium gets the ``players`` folders of the client's prefix (CB: one prefix
  per association; Plutonium: ``storage/<code>/players`` of its one prefix) and of its install folder.

The table is written here, never read from a source: ``{space}`` is the client's private space, ``~`` the console
user's home."""
from pathlib import Path

SAVES = {
    'oldunreal:ut99': ('{space}/game/System64/UnrealTournament.ini', '{space}/game/System64/User.ini', '{space}/game/System/UnrealTournament.ini',
                       '{space}/game/System/User.ini', '{space}/game/Save', '~/.utpg/System/*.ini', '~/.utpg/Save'),
    'oldunreal:ut2004': ('{space}/game/Saves', '{space}/game/System/UT2004.ini', '{space}/game/System/User.ini', '~/.ut2004/System/*.ini',
                         '~/.ut2004/Saves'),
    'openra': ('{space}/support/settings.yaml', '{space}/support/Saves'),
    'odamex': ('~/.odamex/*.cfg', '~/.odamex/*.ods'),
    'cncnet': ('{space}/TS/SUN.ini', '{space}/TS/Keyboard.ini', '{space}/TS/*.SAV', '{space}/TS/Saved Games'),
    'toontown': ('~/.var/app/com.toontownrewritten.Launcher/**/settings.json',),
}
PREFIX_USERS = 'prefix/pfx/drive_c/users/*/AppData/Local'


def saves_of(key, launcher, space, home):
    """The save paths of one standalone content (``oldunreal:ut99``) in ``space``."""
    paths = SAVES.get(key) or SAVES.get(launcher) or ()
    return [p.replace('{space}', str(space)).replace('~', str(home), 1) if p.startswith('~') else p.replace('{space}', str(space)) for p in paths]


def _state(app):
    from ..core.store import JsonStore
    try:
        state = JsonStore(Path(app.settings_dir) / 'community-launchers.json', {}).load() or {}
    except Exception:
        return {}
    return state if isinstance(state, dict) else {}


def _tools(app):
    deps = getattr(app, 'dependencies', None)
    return Path(getattr(deps, 'tools', None) or Path(app.home) / '.local/share/gamedeck/tools')


def standalone(app, state=None):
    """``{shortcut name: {'files': [...]}}`` of the standalone clients placed in their spaces."""
    from ..core import community_standalone_job as job, community_standalone_recipes as recipes
    out, tools, home = {}, _tools(app), Path(app.home)
    names = {p['id']: p['name'] for p in recipes.STANDALONE_PROFILES}
    for pid, saved in (state if state is not None else _state(app)).items():
        if not isinstance(saved, dict) or not saved.get('standalone'):
            continue
        try:
            recipe = recipes.content(saved.get('content'))
        except ValueError:
            continue
        space = job.space_of(tools, pid)
        if not space.is_dir():
            continue
        profile = names.get(recipe['launcher'], '')
        name = recipe['title'] if recipe['title'] == profile else f"{recipe['title']} · {profile}"   # as the shortcut is named
        files = saves_of(recipe['key'], recipe['launcher'], space, home)
        if files:
            out.setdefault(name, {}).setdefault('files', []).extend(files)
    return out


def launchers(state):
    """``{library game id: [(launcher id, association id)]}`` of the games played through CB Launcher or Plutonium."""
    out = {}
    for pid, saved in state.items():
        if isinstance(saved, dict) and saved.get('game_id') and saved.get('launcher_id') in ('cb-launcher', 'plutonium'):
            out.setdefault(str(saved['game_id']), []).append((saved['launcher_id'], str(pid)))
    return out


def plutonium_code(title, store_appid=0):
    """Plutonium's code of a game (``t6``), by its Steam id, else by its name; '' for another game."""
    from ..core.community_plutonium_recipe import GAMES
    try:
        appid = int(store_appid or 0)
    except (TypeError, ValueError):
        appid = 0
    return next((c for c, g in GAMES.items() if appid and appid in g['appids']), '') or next((c for c, g in GAMES.items() if g['name'] == title), '')


def players(app, game, title, row, pairs):
    """The ``players`` folders of one library game: its launchers' prefixes, then its own install folder."""
    tools, files = _tools(app), []
    for launcher, pid in pairs:
        if launcher == 'cb-launcher':
            files.append(str(tools / 'community-cb-associations' / pid / PREFIX_USERS / '*/players'))
        elif (code := plutonium_code(title, (row or {}).get('store_appid'))):
            files.append(str(tools / 'community-plutonium' / PREFIX_USERS / 'Plutonium/storage' / code / 'players'))
    folder = str(game.get('install_dir') or '')
    if files and folder.startswith('/'):
        files += [folder + '/players', folder + '/main/players']
    return list(dict.fromkeys(files))
