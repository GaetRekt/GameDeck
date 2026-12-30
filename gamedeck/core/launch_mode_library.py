"""Commit runner/options and their new mode plan together, without stat under the lock."""
from .launch_modes import LaunchModeError, game_binding
from .launch_mode_plan_refresh import rebind_owned_modes
from .i18n import tr


def update_mode_options(library, previous, patch):
    try:
        plan = rebind_owned_modes(previous, {**previous, **patch}, {'runner', 'compat_tool', 'prefix'})
        expected = game_binding(previous)
        result = {}
        def commit(rows):
            row = next((item for item in rows if item.get('id') == previous['id']), None)
            if row is None or game_binding(row) != expected or row.get('launch_modes') != previous.get('launch_modes'):
                raise LaunchModeError('installation_changed')
            row.update({**patch, 'launch_modes': plan})
            result['game'] = dict(row)
        library.store.mutate(commit)
        return {'ok': True, 'game': result['game']}
    except LaunchModeError:
        return {'ok': False, 'error': tr('Modes de lancement indisponibles pour cette configuration ; aucun changement enregistré.', 'Launch modes unavailable for this setup; no change saved.')}
