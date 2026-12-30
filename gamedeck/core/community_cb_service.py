"""Staged CB association service. Acquisition occurs outside game/store commit locks."""
import json
from .atomic_io import atomic_read_text
from .community_profiles import pair_id,binding_stamp
from . import community_cb_workspace as workspace,community_cb_recipe as recipe,community_cb_short_root as short_root
from .community_cb_inspect import inspect
from .launch_mode_same import same_plan
from .i18n import tr


class CommunityCBService:
    def __init__(self,app,store,lock,mutation_lock):
        self.app,self.store,self.lock,self.mutation_lock=app,store,lock,mutation_lock

    def _state(self):
        with self.store.lock:
            try:raw=atomic_read_text(self.store.path,max_bytes=2*1024*1024)
            except FileNotFoundError:return {}
            try:value=json.loads(raw)
            except (ValueError,RecursionError):raise ValueError(tr('État des associations illisible ; fichier préservé', 'Unreadable association state; file preserved')) from None
            if not isinstance(value,dict):raise ValueError(tr('État des associations invalide ; fichier préservé', 'Invalid association state; file preserved'))
            return value

    def _base(self,game_id):
        if not isinstance(game_id,str) or not game_id or len(game_id)>2048:raise ValueError(tr('Identité du jeu invalide', 'Invalid game identity'))
        game=self.app.library.get(game_id)
        if not isinstance(game,dict) or game.get('id')!=game_id:raise ValueError(tr('Jeu du Catalogue absent', 'Catalog game missing'))
        entry=self.app.catalog.get_many([game.get('catalog_id')]).get(game.get('catalog_id')) or {}
        selected=recipe.base_plan(game,entry)  # the game is validated before anything else is looked at
        selected=short_root.apply(self.app.dependencies.tools,pair_id('cb-launcher',game_id),selected)
        return game,entry,selected

    def configure(self,game_id):
        with self.mutation_lock,self.lock:
            game,entry,selected=self._base(game_id);binding=binding_stamp(game)
            pid=pair_id('cb-launcher',game_id)
            old=self._state().get(pid) or {}
            if not isinstance(old,dict):raise ValueError(tr('Association CB invalide ; fichier préservé', 'Invalid CB association; file preserved'))
        prepared=workspace.prepare(self.app.dependencies,pid,game,entry)
        with self.mutation_lock,self.lock:
            self.app.dependencies._check_running()
            current,new_entry,new_selected=self._base(game_id)
            if binding_stamp(current)!=binding or new_selected!=selected or prepared['binding']!=binding:
                raise ValueError(tr('Jeu modifié pendant la préparation CB ; reconfigurer cette association', 'Game changed during the CB preparation; set this association up again'))
            checked=inspect(self.app.dependencies.tools,pid,new_selected,self.app.user.uid,check=self.app.dependencies._check_running)
            derived=recipe.derived_game(current,new_entry,checked)
            with self.store.lock:
                state=self._state();old=state.get(pid) or {}
                if not isinstance(old,dict):raise ValueError(tr('Association CB invalide ; fichier préservé', 'Invalid CB association; file preserved'))
                state[pid]={'launcher_id':'cb-launcher','game_id':game_id,'binding':binding,
                            'client_version':checked['client_version'],'launch_modes':derived['launch_modes'],
                            'shortcuts':old.get('shortcuts') or {},'pending_shortcuts':old.get('pending_shortcuts') or {}}
                if state[pid]!=old:self.store.save(state)
        return {'ok':True,'pair_id':pid,'state':'configured','launcher':'CB Launcher','game_version':game.get('version') or '',
                'client_version':checked['client_version'],'executed':False}

    def runtime_game(self,pid,account=None,*,verify_runtime=True):
        # Read-only: no downloads, generated wrappers or repairs on a mode-picker read.
        import re
        if not isinstance(pid,str) or not re.fullmatch(r'community-[0-9a-f]{24}',pid):raise ValueError(tr('Association CB invalide', 'Invalid CB association'))
        if account is not None and (type(account) is not int or not 0<account<=0xffffffff):raise ValueError(tr('Compte Steam invalide', 'Invalid Steam account'))
        with self.mutation_lock,self.lock:
            row=self._state().get(pid) or {}
            if not isinstance(row,dict):raise ValueError(tr('Association CB invalide', 'Invalid CB association'))
            game_id=row.get('game_id')
            if row.get('launcher_id')!='cb-launcher' or pair_id('cb-launcher',game_id)!=pid:raise ValueError(tr('Association CB introuvable', 'CB association not found'))
            game,entry,selected=self._base(game_id)
            if row.get('binding')!=binding_stamp(game):raise ValueError(tr('Jeu modifié ; reconfigurer cette association', 'Game changed; set this association up again'))
            checked=inspect(self.app.dependencies.tools,pid,selected,self.app.user.uid,verify_runtime=verify_runtime,check=self.app.dependencies._check_running)
            short_root.check(selected)
            shortcuts=row.get('shortcuts') or {}
            if not isinstance(shortcuts,dict) or len(shortcuts)>32 or any(not isinstance(k,str) or not k.isdigit() or not 0<int(k)<=0xffffffff or type(v) is not int or not 0x80000000<=v<=0xffffffff for k,v in shortcuts.items()):
                raise ValueError('Raccourcis CB invalides')
            ids=set(shortcuts.values())
            appid=shortcuts.get(str(account)) if account is not None else next(iter(ids)) if len(ids)==1 else None
            derived=recipe.derived_game(game,entry,checked,appid)
            if not same_plan(row.get('launch_modes'),derived['launch_modes']):raise ValueError(tr('Client modifié ; reconfigurer cette association', 'Client changed; set this association up again'))
            derived['launch_modes']=row['launch_modes']  # the plan kept: its revision is the one the shortcut asks with
            return {**derived,'community_client_version':checked['client_version']}
