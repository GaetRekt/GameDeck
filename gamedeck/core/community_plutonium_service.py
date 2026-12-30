"""Staged Plutonium association service. Acquisition occurs outside game/store commit locks.

One private client shared by every base game; each association owns its Steam shortcut.
Before the official updater has run once, the shortcut only offers the client's own
connection/update window; afterwards it offers the game's modes.
"""
import json
import re
from pathlib import Path
from . import community_plutonium_recipe as recipe,community_plutonium_user as user_files,community_plutonium_view as language_view
from .community_plutonium_asset import acquire
from .community_profiles import pair_id,binding_stamp
from .community_join import CONFIGS as JOIN_KEYS
from .launch_modes import prepare_modes
from .launch_mode_same import placed_mode,same_plan
from .managed_runtime_tree import tool_lease
from .runners import find_executable
from .i18n import tr

LAUNCHER_ID='plutonium'
RECIPE_ID='plutonium-v1'


def _prepare_user(manager,selected,artifact=None,python=None,refresh=False):
    if manager.user is None or not manager.user.privileged:
        return user_files.prepare_user(manager.tools,selected,artifact,refresh)
    python=python or find_executable('python3',manager.home)
    if not python:raise ValueError(tr('Python utilisateur nécessaire pour préparer le client Plutonium', 'User Python needed to prepare the Plutonium client'))
    request=json.dumps({'tools':str(manager.tools),'selected':selected,'artifact':artifact,'refresh':refresh})
    result=manager.user.run([python,'-I',str(Path(user_files.__file__))],input=request,capture_output=True,text=True,timeout=30)
    try:reply=json.loads(result.stdout)
    except (ValueError,TypeError):raise ValueError(tr('Préparation privée Plutonium non confirmée', 'Private Plutonium preparation not confirmed')) from None
    if result.returncode or not isinstance(reply,dict) or reply.get('ok') is not True:raise ValueError(tr('Préparation privée Plutonium refusée ; contenu utilisateur préservé', 'Private Plutonium preparation refused; user content preserved'))
    return reply


def prepare(manager,selected,refresh=False):
    python=None
    if manager.user is not None and manager.user.privileged:
        manager._check_running()
        status=manager.ensure_python();python=status.get('path') if status.get('ok') else None
        if not python:raise ValueError(tr('Python utilisateur non disponible pour préparer le client Plutonium', 'User Python unavailable to prepare the Plutonium client'))
    with tool_lease(manager,'plutonium-workspace'):
        if refresh:  # Existing association: its game path and language view only; no download, no client file.
            with manager._commit_lock:
                manager._check_running();return _prepare_user(manager,selected,python=python,refresh=True)
        with manager._commit_lock:
            manager._check_running();_prepare_user(manager,selected,python=python)
        acquired=acquire(manager)  # Network outside the commit lock; never a Windows execution.
        with manager._commit_lock:
            manager._check_running();result=_prepare_user(manager,selected,acquired['path'],python=python);manager._check_running()
    return result


def workspace(tools):
    """Read-only view of the private client."""
    root=Path(tools)/user_files.ROOT;prefix=root/'prefix'
    if root.is_symlink() or not root.is_dir():raise ValueError(tr('Client Plutonium à préparer', 'Plutonium client to prepare'))
    return {'root':str(root),'prefix':str(prefix),'client':str(recipe.client_dir(prefix)),'ready':recipe.client_ready(prefix)}


def shown_language(selected):
    """Sentence naming the one language of a multilingual base that the client is shown, or ''."""
    layout=language_view.plan(selected['install_root']) if selected.get('code') in language_view.CODES else None
    if not layout:return ''
    from .game_language import NAMES
    key=language_view.chosen(selected['install_root'],layout[3])
    return tr(f' Langue présentée à Plutonium : {NAMES.get(key,key)} (elle suit la langue réglée dans la fiche du jeu ; si le client refuse ses archives, en choisir une autre).', f' Language shown to Plutonium: {NAMES.get(key,key)} (it follows the language set on the game page; if the client refuses its archives, choose another).')


def derived_game(game,selected,space,appid=None):
    if appid is not None and (type(appid) is not int or not 0x80000000<=appid<=0xffffffff or appid==game.get('steam_appid')):
        raise ValueError(tr('Raccourci privé Plutonium invalide', 'Invalid private Plutonium shortcut'))
    pair=pair_id(LAUNCHER_ID,game['id']);client=Path(space['client'])
    # Deliberate allowlist: no base prefix, Online-Fix, source, catalogue or launch options.
    derived={'runner':'proton','compat_tool':game.get('compat_tool') if game.get('runner')=='proton' else None,
             'id':pair,'community_pair_id':pair,'title':str(game.get('title') or selected['name'])[:200]+' · Plutonium',
             'install_dir':str(client),'executable':str(client/recipe.BOOTSTRAPPER['name']),'prefix':space['prefix'],'steam_appid':appid}
    targets=recipe.launch_targets(selected,bool(space['ready']))
    # The mode picker needs a real choice: before the client exists the shortcut opens its login directly.
    if len(targets)>1:derived['launch_modes']=prepare_modes(derived,targets,RECIPE_ID)
    return derived


def _grew(saved,now):
    """Every mode of the saved plan is in the new one unchanged, and the new one has more."""
    if not isinstance(saved,dict) or not isinstance(now,dict) or any(saved.get(k)!=now.get(k) for k in ('schema','game_binding','recipe')):return False
    old,new=saved.get('modes'),now.get('modes')
    try:return isinstance(old,list) and isinstance(new,list) and len(new)>len(old)>0 and all(placed_mode(row) in [placed_mode(other) for other in new] for row in old)
    except (TypeError,KeyError,IndexError):return False


class CommunityPlutoniumService:
    def __init__(self,app,store,lock,mutation_lock,read_state):
        self.app,self.store,self.lock,self.mutation_lock,self._state=app,store,lock,mutation_lock,read_state

    def _base(self,game_id):
        if not isinstance(game_id,str) or not game_id or len(game_id)>2048:raise ValueError(tr('Identité du jeu invalide', 'Invalid game identity'))
        game=self.app.library.get(game_id)
        if not isinstance(game,dict) or game.get('id')!=game_id:raise ValueError(tr('Jeu du Catalogue absent', 'Catalog game missing'))
        entry=self.app.catalog.get_many([game.get('catalog_id')]).get(game.get('catalog_id')) or {}
        if entry.get('installed_game_id')!=game_id:raise ValueError(tr('Association du Catalogue du jeu non vérifiée', 'Catalog association of the game not verified'))
        return game,recipe.base_plan(game,entry)

    def configure(self,game_id):
        with self.mutation_lock,self.lock:
            game,selected=self._base(game_id);binding=binding_stamp(game)
            pid=pair_id(LAUNCHER_ID,game_id)
            if not isinstance(self._state().get(pid) or {},dict):raise ValueError(tr('Association Plutonium invalide ; fichier préservé', 'Invalid Plutonium association; file preserved'))
        prepare(self.app.dependencies,selected)
        with self.mutation_lock,self.lock:
            self.app.dependencies._check_running()
            current,new_selected=self._base(game_id)
            if binding_stamp(current)!=binding or new_selected!=selected:
                raise ValueError(tr('Jeu modifié pendant la préparation Plutonium ; reconfigurer cette association', 'Game changed during the Plutonium preparation; set this association up again'))
            space=workspace(self.app.dependencies.tools);derived=derived_game(current,new_selected,space)
            with self.store.lock:
                state=self._state();old=state.get(pid) or {}
                if not isinstance(old,dict):raise ValueError(tr('Association Plutonium invalide ; fichier préservé', 'Invalid Plutonium association; file preserved'))
                state[pid]={'launcher_id':LAUNCHER_ID,'game_id':game_id,'binding':binding,'client_ready':bool(space['ready']),
                            'launch_modes':derived.get('launch_modes'),'shortcuts':old.get('shortcuts') or {},'pending_shortcuts':old.get('pending_shortcuts') or {}}
                if state[pid]!=old:self.store.save(state)
        return {'ok':True,'pair_id':pid,'state':'configured','launcher':'Plutonium','game_version':game.get('version') or '',
                'client_ready':bool(space['ready']),'executed':False}

    def refresh_language(self,game_id):
        """After the base game's language changed: show the client that language. False without an association."""
        with self.mutation_lock,self.lock:
            row=self._state().get(pair_id(LAUNCHER_ID,game_id)) if isinstance(game_id,str) else None
            if not isinstance(row,dict) or row.get('launcher_id')!=LAUNCHER_ID:return False
            _,selected=self._base(game_id)
        prepare(self.app.dependencies,selected,refresh=True)
        return True

    def runtime_game(self,pid,account=None):
        # Read-only: no downloads, generated wrappers or repairs on a mode-picker read.
        if not isinstance(pid,str) or not re.fullmatch(r'community-[0-9a-f]{24}',pid):raise ValueError(tr('Association Plutonium invalide', 'Invalid Plutonium association'))
        if account is not None and (type(account) is not int or not 0<account<=0xffffffff):raise ValueError(tr('Compte Steam invalide', 'Invalid Steam account'))
        with self.mutation_lock,self.lock:
            row=self._state().get(pid) or {}
            if not isinstance(row,dict):raise ValueError(tr('Association Plutonium invalide', 'Invalid Plutonium association'))
            game_id=row.get('game_id')
            if row.get('launcher_id')!=LAUNCHER_ID or pair_id(LAUNCHER_ID,game_id)!=pid:raise ValueError(tr('Association Plutonium introuvable', 'Plutonium association not found'))
            game,selected=self._base(game_id)
            if row.get('binding')!=binding_stamp(game):raise ValueError(tr('Jeu modifié ; reconfigurer cette association', 'Game changed; set this association up again'))
            shortcuts=row.get('shortcuts') or {}
            if not isinstance(shortcuts,dict) or len(shortcuts)>32 or any(not isinstance(k,str) or not k.isdigit() or not 0<int(k)<=0xffffffff or type(v) is not int or not 0x80000000<=v<=0xffffffff for k,v in shortcuts.items()):
                raise ValueError('Raccourcis Plutonium invalides')
            ids=set(shortcuts.values())
            appid=shortcuts.get(str(account)) if account is not None else next(iter(ids)) if len(ids)==1 else None
            derived=derived_game(game,selected,workspace(self.app.dependencies.tools),appid)
            if isinstance(row.get('launch_modes'),dict) and same_plan(row['launch_modes'],derived.get('launch_modes')):
                derived['launch_modes']=row['launch_modes']  # the plan kept: its revision is the one the shortcut asks with
            elif derived.get('launch_modes')!=row.get('launch_modes'):
                if not _grew(row.get('launch_modes'),derived.get('launch_modes')):raise ValueError(tr('Client Plutonium modifié ; vérifier le raccourci depuis Launchers', 'Plutonium client changed; check the shortcut from Launchers'))
                with self.store.lock:  # A mode GameDeck newly recognises: the association keeps working and gains it.
                    state=self._state()
                    if state.get(pid)==row:state[pid]={**row,'launch_modes':derived['launch_modes']};self.store.save(state)
            return derived

    def candidates(self,games,entries):
        rows=[];state=self._state()
        for game in games:
            entry=entries.get(game.get('catalog_id')) or {}
            if not recipe.game_code(entry) or entry.get('installed_game_id')!=game.get('id'):continue
            reason='';associated=False;ready=False;pid=pair_id(LAUNCHER_ID,game['id']);plan={}
            try:plan=recipe.base_plan(game,entry)
            except (ValueError,OSError) as exc:reason=str(exc)
            if not reason:
                saved=state.get(pid) if isinstance(state.get(pid),dict) else {}
                associated=saved.get('launcher_id')==LAUNCHER_ID and saved.get('binding')==binding_stamp(game)
                try:ready=workspace(self.app.dependencies.tools)['ready']
                except (ValueError,OSError):ready=False
            stale=associated and ready and not saved.get('client_ready')
            rows.append({'game_id':game['id'],'pair_id':pid,'title':str(game.get('title') or '')[:200],'game_version':str(game.get('version') or '')[:100],
                         'ready':not reason,'reason':reason,'associated':associated and not stale,'client_ready':ready,
                         'join':associated and ready and not stale and any(m['key'] in JOIN_KEYS for m in plan.get('modes',[])),
                         'service_mode':'connect' if associated and ready and not stale and any(m.get('id')=='connect' for m in ((saved.get('launch_modes') or {}).get('modes') or [])) else None,
                         'ready_reason':(tr('Client installé. Si le compte Plutonium n’est pas connecté ou si le client doit se mettre à jour : « Connexion et mise à jour ».', 'Client installed. If your Plutonium account is not signed in or the client needs an update, use “Sign-in and update”.')+shown_language(plan) if associated and ready and not stale
                                         else tr('Client installé : vérifier le raccourci pour activer les modes du jeu.', 'Client installed: check the shortcut to enable the game’s modes.') if stale
                                         else tr('Raccourci créé : le lancer depuis Steam pour télécharger le client et connecter le compte Plutonium, fermer la fenêtre, puis revenir vérifier le raccourci.', 'Shortcut created: launch it from Steam to download the client and sign in to your Plutonium account, close the window, then come back to check the shortcut.') if associated
                                         else tr('Le client officiel sera préparé dans un espace privé ; le jeu de base n’est pas modifié. Un compte Plutonium gratuit est nécessaire pour jouer en ligne ; « Play offline » (solo, LAN) s’en passe.', 'The official client will be prepared in a private space; the base game is not modified. A free Plutonium account is needed to play online; “Play offline” (solo, LAN) does without.'))})
        return rows
