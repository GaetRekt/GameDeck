"""Attach only locally reviewed modes; keep unknown installers' explicit selection."""
from pathlib import Path
from .launch_mode_recipes import reviewed_install_modes
from .launch_modes import LaunchModeError


def service_ready(installer):
    service = getattr(getattr(installer, 'steam', None), 'launch_modes', None)
    return bool(service and service.active)


def reviewed_anchor(pipe, job, temp, analysis):
    if not service_ready(pipe.installer):return None
    root = Path(temp['install_dir'])
    candidate = next((row for row in analysis['candidates'] if row.get('path') == str(root/'CoD2SP_s.exe')), None)
    if candidate is None:return None
    game = {**temp, 'executable': candidate['path']}
    if reviewed_install_modes(game, job) is None:return None
    return {**candidate, 'launch_modes_anchor': True}


def attach_install_modes(installer, game, job, existing=None):
    previous = (existing or {}).get('launch_modes')
    if service_ready(installer) or job.get('launch_modes_required') or previous is not None:
        plan = reviewed_install_modes(game, job)
        if plan is not None:
            game['launch_modes'] = plan
            return game
    if previous is not None:
        # A confirmed update may refresh file snapshots for the SAME installation,
        # source and runner, using only targets already approved by the old plan.
        # Validate its full structure/hash against the saved snapshots first; never
        # accept arbitrary new executable names from an update manifest.
        from .launch_mode_plan_refresh import refresh_owned_modes
        game['launch_modes'] = refresh_owned_modes(game, previous)
    elif job.get('launch_modes_required'):
        raise LaunchModeError('reviewed_modes_unavailable')
    return game


def registration_candidates(pipe, job, temp, analysis):
    from .launcher_loader import mark_loader;mark_loader(analysis)  # A Steam-emulator loader whose settings name the game is the launcher.
    anchor = reviewed_anchor(pipe, job, temp, analysis)
    if anchor is not None:job = pipe._patch(job['id'], launch_modes_required=True)
    return analysis['candidates'], job, anchor or analysis.get('recommended')
