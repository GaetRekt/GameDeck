"""Keep an update's existing destination, runner and prefix; no fresh installation."""
from pathlib import Path
from .i18n import tr


def update_context(pipe, job, temp, runner, compat_tool):
    if not job.get('update_mode') or runner not in {'wine','proton','umu'}:return temp,runner,compat_tool
    existing=pipe.library.get(job.get('update_target_game_id'))
    target=pipe._update_target(job)
    if not existing or not target or not Path(target).is_dir():raise RuntimeError(tr('Installation cible de mise à jour introuvable', 'Installation to update not found'))
    chosen=existing.get('runner') or runner
    if chosen not in {'wine','proton','umu'}:raise RuntimeError(tr('Mise à jour Windows incompatible avec le runner existant', 'Windows update incompatible with the existing runner'))
    compat_tool=existing.get('compat_tool') or compat_tool
    prefix=existing.get('prefix') or str(pipe.home/'Games/GameDeck/Prefixes'/str(existing['id'])/chosen)
    if not Path(prefix).is_absolute() or Path(prefix) in {Path('/'),pipe.home}:raise RuntimeError(tr('Préfixe de mise à jour invalide', 'Invalid update prefix'))
    return {**temp,'runner':chosen,'prefix':prefix,'install_dir':str(target),'compat_tool':compat_tool},chosen,compat_tool
