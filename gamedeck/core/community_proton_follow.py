"""A game's Proton changed through GameDeck: its community launchers follow it.

A CB Launcher or Plutonium association is stamped with the base game it was set up on (`binding_stamp`), Proton
included, since the launcher's client starts with the game's Proton. Moving a game to the newest GE-Proton (its page's
proposal, or its options) left each of its associations « Game changed; set this association up again »: the
launcher's modes were withheld and its « Jouer » closed at once.

Only a change of Proton is followed, and only for an association that was current for the game as it was and whose
kept plan of modes is the one that game gives: it is stamped for the game as it is now and its plan made anew for the
new Proton. Anything else stays as it was, to be set up again from Launchers. Nothing is downloaded nor run: the
client is read the way its mode picker reads it.
"""
from .community_profiles import binding_stamp
from .launch_mode_same import same_plan

_FIELD = 'compat_tool'


def proton_only(previous, current):
    """True when `current` is `previous` with another Proton and nothing else an association is stamped with."""
    return (isinstance(previous, dict) and isinstance(current, dict) and bool(previous.get('id'))
            and previous.get('id') == current.get('id') and previous.get(_FIELD) != current.get(_FIELD)
            and binding_stamp({**previous, _FIELD: current.get(_FIELD)}) == binding_stamp(current))


def _plans(launchers, row, pid, previous, current):
    """(plan the game as it was gives, plan the game as it is gives) for this association, or None."""
    app = launchers.app
    if row.get('launcher_id') == 'cb-launcher':
        from . import community_cb_recipe as recipe, community_cb_short_root as short_root
        from .community_cb_inspect import inspect
        entry = app.catalog.get_many([current.get('catalog_id')]).get(current.get('catalog_id')) or {}
        selected = short_root.apply(app.dependencies.tools, pid, recipe.base_plan(current, entry))
        checked = inspect(app.dependencies.tools, pid, selected, app.user.uid, check=app.dependencies._check_running)
        return (recipe.derived_game(previous, entry, checked).get('launch_modes'),
                recipe.derived_game(current, entry, checked).get('launch_modes'))
    if row.get('launcher_id') == 'plutonium':
        from .community_plutonium_service import derived_game, workspace
        _, selected = launchers.plutonium._base(current['id'])
        space = workspace(app.dependencies.tools)
        return derived_game(previous, selected, space).get('launch_modes'), derived_game(current, selected, space).get('launch_modes')
    return None


def follow(launchers, previous, current):
    """Pair ids of the associations of this game that now follow its new Proton (sorted); [] when none had to."""
    if not proton_only(previous, current):
        return []
    was, now = binding_stamp(previous), binding_stamp(current)
    with launchers.lock:
        changed = {}
        for pid, row in sorted(launchers.cb._state().items()):
            if not isinstance(row, dict) or row.get('game_id') != current['id'] or row.get('binding') != was:
                continue
            plans = _plans(launchers, row, pid, previous, current)
            if not plans or not isinstance(row.get('launch_modes'), dict) or not isinstance(plans[1], dict):
                continue
            if not same_plan(row['launch_modes'], plans[0]):
                continue   # the client or the game's files moved too: set up again, as before
            changed[pid] = (row, {**row, 'binding': now, 'launch_modes': plans[1]})
        if not changed:
            return []
        with launchers.store.lock:
            state = launchers.cb._state()
            done = [pid for pid, (row, new) in changed.items() if state.get(pid) == row]
            for pid in done:
                state[pid] = changed[pid][1]
            if done:
                launchers.store.save(state)
    return sorted(done)


def carry(app, lock, before, result):
    """After a game's entry changed (`result`, the library's answer): when only its Proton did, its launchers follow and the
    launchers of their Steam shortcuts are written again. `launchers_followed` says which, None when they could not."""
    if not before or not isinstance(result, dict) or not result.get('ok'):
        return
    try:
        from .community_access import service_for
        from .community_refresh import refresh
        launchers = service_for(app, lock)
        result['launchers_followed'] = follow(launchers, before, result['game'])
        for pid in result['launchers_followed']:
            refresh(launchers, pid)   # their shortcuts' launchers name the new Proton too
    except (ValueError, OSError, RuntimeError, TypeError, KeyError, AttributeError):
        result['launchers_followed'] = None   # left to be set up again from Launchers, as before
