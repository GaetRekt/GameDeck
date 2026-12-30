"""Prepare one CB workspace as its user; never executes a client or changes a game."""
import json
import re
from pathlib import Path
from . import community_cb_asset as asset,community_cb_config as cfg,community_cb_workspace_user as user_files
from .community_profiles import binding_stamp
from .managed_runtime_tree import tool_lease
from .runners import find_executable
from . import community_cb_runtime as runtime
from .i18n import tr


def _prepare_user(manager,pair,selected,artifact=None,python=None):
    if manager.user is None or not manager.user.privileged:
        return user_files.prepare_user(manager.tools,pair,selected,artifact)
    python=python or find_executable('python3',manager.home)
    if not python:raise ValueError(tr('Python utilisateur nécessaire pour préparer le client CB', 'User Python needed to prepare the CB client'))
    request=json.dumps({'tools':str(manager.tools),'pair':pair,'selected':selected,'artifact':artifact})
    result=manager.user.run([python,'-I',str(Path(user_files.__file__))],input=request,capture_output=True,text=True,timeout=15)
    try:reply=json.loads(result.stdout)
    except (ValueError,TypeError):raise ValueError(tr('Préparation privée CB non confirmée', 'Private CB preparation not confirmed')) from None
    if result.returncode or not isinstance(reply,dict) or reply.get('ok') is not True:raise ValueError(tr('Préparation privée CB refusée ; contenu utilisateur préservé', 'Private CB preparation refused; user content preserved'))
    return reply


def prepare(manager,pair,game,entry):
    if not isinstance(pair,str) or not re.fullmatch(r'community-[a-f0-9]{24}',pair):raise ValueError(tr('Paire CB invalide', 'Invalid CB pair'))
    from .community_cb_short_root import apply
    selected=apply(manager.tools,pair,cfg.plan(game,entry));binding=binding_stamp(game)
    python=None
    if manager.user is not None and manager.user.privileged:
        manager._check_running()
        # Probe/reuse first, acquire only if missing; never while holding the commit lock.
        status=manager.ensure_python();python=status.get('path') if status.get('ok') else None
        if not python:raise ValueError(tr('Python utilisateur non disponible pour préparer le client CB', 'User Python unavailable to prepare the CB client'))
    with tool_lease(manager,'cb-workspace-'+str(pair)):
        with manager._commit_lock:
            manager._check_running();_prepare_user(manager,pair,selected,python=python)
        acquired=asset.acquire(manager)  # Network outside the commit lock; never a Windows execution.
        with manager._commit_lock:
            manager._check_running();result=_prepare_user(manager,pair,selected,acquired['path'],python=python);manager._check_running()
        runtime.prepare(manager,pair)  # Complete CEF/UI before advertising an association.
    return {**result,'binding':binding,'plan':selected}
