"""Generate a separate account-owned wrapper; the base shortcut is never modified."""
from pathlib import Path
import re
from .community_profiles import binding_stamp,same_client
from .community_artwork_source import artwork_from
from .i18n import tr


def payload(service,pid,account_id):
    if not isinstance(pid,str) or not re.fullmatch(r'community-[0-9a-f]{24}',pid):raise ValueError(tr('Association invalide', 'Invalid association'))
    if type(account_id) is not int or not 0<account_id<=0xffffffff:raise ValueError(tr('Compte Steam actif requis', 'Active Steam account required'))
    saved=service.cb._state().get(pid)
    if not isinstance(saved,dict):raise ValueError(tr('Association introuvable', 'Association not found'))
    if saved.get('launcher_id')=='cb-launcher':
        if not getattr(getattr(service.app,'launch_modes',None),'active',False):raise ValueError(tr('Choix Solo/Multijoueur indisponible ; relancer la configuration', 'Single-player/multiplayer choice unavailable; try the setup again'))
        derived=service.cb.runtime_game(pid,account_id)
        result=service.app.steam.payload(derived)
        return {**result,'pair_id':pid,'account_id':account_id,'client_version':derived['community_client_version'],'client_version_state':'verified-local',
                # Steam's own keyboard/mouse template: these bases' menus are pointer-driven (CoD2, CoD4, IW4x).
                # Not for Black Ops 4, which plays with a gamepad: the template would take it away.
                'input_recipe':None if derived.get('community_cb_code')=='bo4' else 'cb-cod2-kbm-v1',**artwork_from(service,saved)}
    if saved.get('standalone') is True:return service.standalone.payload(pid,account_id)
    if saved.get('launcher_id')=='plutonium':
        if not getattr(getattr(service.app,'launch_modes',None),'active',False):raise ValueError(tr('Choix du mode indisponible ; relancer la configuration', 'Mode choice unavailable; try the setup again'))
        derived=service.plutonium.runtime_game(pid,account_id)
        return {**service.app.steam.payload(derived),'pair_id':pid,'account_id':account_id,'client_version':None,'client_version_state':'self-updating',**artwork_from(service,saved)}
    profile,game=service._validated(saved['launcher_id'],saved['game_id'])
    if binding_stamp(game)!=saved.get('binding') or not same_client(saved.get('client_identity'),Path(game['install_dir']),profile):
        raise ValueError(tr('Jeu ou client modifié ; reconfigurer cette association', 'Game or client changed; set this association up again'))
    # Existing Northstar profile keeps the base runtime/prefix and a distinct wrapper.
    derived={**game,'title':str(game.get('title') or profile['game'])+' · '+profile['name'],
             'executable':str(Path(game['install_dir'])/profile['client_files'][0]),
             'community_pair_id':pid,'steam_appid':(saved.get('shortcuts') or {}).get(str(account_id))}
    result=service.app.steam.payload(derived)
    return {**result,'pair_id':pid,'account_id':account_id,'client_version':None,'client_version_state':'unknown',**artwork_from(service,saved)}
