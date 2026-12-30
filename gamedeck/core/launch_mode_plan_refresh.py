"""Only an explicit successful update can refresh a previously owned mode plan."""
from .launch_modes import LaunchModeError, game_binding, prepare_modes, validate_plan


def refresh_owned_modes(game, previous):
    # Binding covers installation, source, prefix, runner and compat. A change
    # requires explicit mode configuration instead of silently choosing Solo.
    rows = validate_plan(game, previous)
    return prepare_modes(game, [{key: row[key] for key in ('id', 'label', 'executable', 'arguments')}
                               for row in rows], previous['recipe'])


def rebind_owned_modes(previous, current, allowed_fields):
    plan = previous.get('launch_modes')
    if plan is None:return None
    rows = validate_plan(previous, plan)
    expected = {**previous, **{field: current.get(field) for field in allowed_fields}}
    if game_binding(expected) != game_binding(current):raise LaunchModeError('installation_changed')
    return prepare_modes(current, [{key: row[key] for key in ('id', 'label', 'executable', 'arguments')}
                                   for row in rows], plan['recipe'])
