"""Recipes are local reviews of actual installer bytes, never title-based guesses."""
from pathlib import Path
from .inno_components import component_policy
from .launch_modes import LaunchModeError, prepare_modes

RECIPES = {
    'cod2-dodi-private-v2': [
        {'id': 'solo', 'label': 'Solo', 'executable': 'CoD2SP_s.exe'},
        {'id': 'multiplayer', 'label': 'Multijoueur', 'executable': 'CoD2MP_s.exe'},
    ],
}


def reviewed_install_modes(game, job):
    """Run before payload cleanup. Persisted flags alone cannot authorize a recipe."""
    if not isinstance(job, dict) or not isinstance(game, dict) or game.get('runner') not in {'wine', 'proton', 'umu'}:
        return None
    setup = job.get('installer_candidate')
    if not isinstance(setup, str) or not setup:
        return None
    policy = component_policy(setup)  # Re-read the exact bytes, without following a symlink.
    recipe_id = (policy or {}).get('id')
    targets = RECIPES.get(recipe_id)
    if not targets:
        return None
    try:
        root = Path(game['install_dir'])
        current = Path(game['executable']).relative_to(root).as_posix()
        if current not in {target['executable'] for target in targets}:
            return None
        return prepare_modes(game, targets, recipe_id)
    except (LaunchModeError, ValueError, TypeError, KeyError):
        # Unknown/incomplete layouts keep the existing explicit launcher selection.
        return None
