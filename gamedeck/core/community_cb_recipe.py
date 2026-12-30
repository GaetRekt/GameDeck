"""Local recipe for the bases listed in cfg.CONFIGURABLE. Remote metadata never supplies commands or a launch plan."""
from pathlib import Path
from . import community_cb_config as cfg
from .community_profiles import pair_id,regular_inside
from .inno_installer import is_windows_pe
from .launch_modes import prepare_modes
from .i18n import tr


def base_plan(game,entry):
    key=cfg.base_key(entry)
    if key not in cfg.CONFIGURABLE:
        raise ValueError(tr('Configuration automatique CB non disponible pour ce jeu dans cette recette', 'Automatic CB setup unavailable for this game in this recipe'))
    selected=cfg.plan(game,entry)
    if key in cfg.ONLINE_ONLY:return selected  # Black Ops 4: no Solo program, its two modes are CB's own client
    root=Path(selected['install_root']);solo=cfg.SOLO[key].casefold()
    matches=[p for p in root.iterdir() if p.name.casefold()==solo]
    if len(matches)!=1 or not regular_inside(root,matches[0].name) or not is_windows_pe(matches[0]):
        raise ValueError(tr('Fichiers solo du jeu nécessaires absents ou invalides', 'Required single-player game files missing or invalid'))
    return selected


def derived_game(game,entry,workspace,appid=None):
    code=base_plan(game,entry)['code']
    if appid is not None and (type(appid) is not int or not 0x80000000<=appid<=0xffffffff or appid==game.get('steam_appid')):
        raise ValueError(tr('Raccourci privé CB invalide', 'Invalid private CB shortcut'))
    pair=pair_id('cb-launcher',game['id'])
    root=Path(workspace['root'])
    if root.name!=pair or workspace.get('executable')!=str(root/'cb-launcher.exe') or workspace.get('prefix')!=str(root/'prefix'):
        raise ValueError(tr('Espace privé CB incohérent', 'Inconsistent private CB space'))
    # Deliberate allowlist: no base prefix, Online-Fix, source, catalogue or launch options.
    derived={key:game.get(key) for key in ('runner','compat_tool')}
    derived.update(id=pair,community_pair_id=pair,title=str(game.get('title') or 'Call of Duty')[:200]+' · CB Launcher',
                   install_dir=str(root),executable=str(root/'cb-launcher.exe'),prefix=str(root/'prefix'),steam_appid=appid)
    targets=[{'id':mode,'label':label,'executable':'cb-launcher.exe',
              'arguments':['-portable','-noupdate','-launch',code,'-mode',mode_code]}
             for mode,label,mode_code in cfg.modes(code)]
    derived['launch_modes']=prepare_modes(derived,targets,'cb-'+code+'-v3.6.2')
    derived['community_cb_code']=code
    from .community_cb_client_dll import rules
    derived['community_dll_overrides']=rules(code)  # Black Ops 4 loads CB's own client
    return derived
