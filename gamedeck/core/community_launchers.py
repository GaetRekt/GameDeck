"""Persistent client/base-game associations. Never mutates the base library or game."""
import threading
import uuid
import re
from .community_profiles import profile_by_id, pair_id, binding_stamp, client_identity
from .community_standalone_recipes import STANDALONE
from .community_candidates import candidates
from .store import JsonStore
from pathlib import Path; from .i18n import tr

class CommunityLaunchers:
    def __init__(self, app, mutation_lock=None):
        self.app=app;self.lock=mutation_lock if mutation_lock is not None else threading.RLock()
        self.store=JsonStore(Path(app.settings_dir)/'community-launchers.json',{})
        from ..domains.ludusavi_sync import follow_associations;follow_associations(app,self.store)   # A client placed or removed is told to Ludusavi
        from .community_cb_service import CommunityCBService
        self.cb=CommunityCBService(app,self.store,self.lock,self.lock)
        from .community_plutonium_service import CommunityPlutoniumService
        self.plutonium=CommunityPlutoniumService(app,self.store,self.lock,self.lock,self.cb._state)
        from .community_standalone_service import CommunityStandaloneService
        self.standalone=CommunityStandaloneService(app,self.store,self.lock,self.lock,self.cb._state)

    def listing(self):
        from .community_listing import listing
        return listing(self)

    def _validated(self, launcher_id, game_id):
        if not isinstance(game_id,str) or not game_id or len(game_id)>2048: raise ValueError(tr('Identité du jeu invalide', 'Invalid game identity'))
        profile=profile_by_id(launcher_id)
        if not profile or not profile.get('configurable'): raise ValueError(tr('Profil de configuration non disponible', 'Configuration profile unavailable'))
        if launcher_id=='cb-launcher':return profile,self.cb._base(game_id)[0]
        game=self.app.library.get(game_id)
        if not game: raise ValueError(tr('Jeu du Catalogue absent', 'Catalog game missing'))
        rows=candidates(self.app,profile,[game])
        if not rows: raise ValueError(tr('Ce jeu n’est pas pris en charge par ce client', 'This game does not match the launcher'))
        if not rows[0]['ready']: raise ValueError(rows[0]['reason'])
        return profile,game

    def configure(self, launcher_id, game_id):
        if launcher_id=='cb-launcher':return self.cb.configure(game_id)
        if launcher_id=='plutonium':return self.plutonium.configure(game_id)
        if launcher_id in STANDALONE:return self.standalone.configure(game_id)
        with self.lock:
            profile,game=self._validated(launcher_id,game_id)
            pid=pair_id(launcher_id,game_id)
            binding= binding_stamp(game);client=client_identity(Path(game['install_dir']),profile)
            with self.store.lock:
                state=self.store.load();old=state.get(pid) or {}
                # Reconfiguration keeps this pair's account-scoped shortcuts, never the base AppID.
                state[pid]={'launcher_id':launcher_id,'game_id':game_id,'binding':binding,
                            'client_identity':client,'shortcuts':old.get('shortcuts') or {},'pending_shortcuts':old.get('pending_shortcuts') or {}}
                if old!=state[pid]: self.store.save(state)
            return {'ok':True,'pair_id':pid,'state':'configured','launcher':profile['name'],'game_version':game.get('version') or ''}

    # Standalone clients: the background acquisition « Installer » started, read and stopped by pair.
    def standalone_job(self,pid):return self.standalone.job(pid)
    def standalone_cancel(self,pid):return self.standalone.cancel(pid)

    def context(self, app_id):
        from .community_context import context
        with self.lock:return context(self.app,self.cb._state(),app_id)
    def remove(self,pid,account_id):
        from .community_remove import remove;return remove(self,pid,account_id)

    def payload(self, pid, account_id):
        from .community_payload import payload
        with self.lock:return payload(self,pid,account_id)

    def claim_shortcut(self,pid,account_id):
        with self.lock:
            self.payload(pid,account_id)
            with self.store.lock:
                state=self.store.load();row=state[pid];pending=row.setdefault('pending_shortcuts',{})
                account=str(account_id)
                if (row.get('shortcuts') or {}).get(account) or pending.get(account): return {'ok':True,'create':False}
                if len(pending)>=32: raise ValueError(tr('Trop de créations en attente', 'Too many creations pending'))
                claim=uuid.uuid4().hex;pending[account]=claim;self.store.save(state)
            return {'ok':True,'create':True,'claim_id':claim}

    def release_shortcut(self,pid,account_id,claim_id):
        # Only the caller that received this nonce may abandon a claim before AddShortcut.
        if not isinstance(pid,str) or not re.fullmatch(r'community-[0-9a-f]{24}',pid): raise ValueError(tr('Association invalide', 'Invalid association'))
        if isinstance(account_id,bool) or not isinstance(account_id,int) or not 0<account_id<=0xffffffff: raise ValueError(tr('Compte Steam invalide', 'Invalid Steam account'))
        if not isinstance(claim_id,str) or not re.fullmatch(r'[0-9a-f]{32}',claim_id): raise ValueError(tr('Réservation invalide', 'Invalid reservation'))
        with self.lock,self.store.lock:
            state=self.store.load();row=state.get(pid) or {};account=str(account_id)
            pending=row.get('pending_shortcuts') or {}
            if (row.get('shortcuts') or {}).get(account) or pending.get(account)!=claim_id: return {'ok':True,'released':False}
            row['pending_shortcuts'].pop(account);self.store.save(state)
            return {'ok':True,'released':True}

    def set_shortcut(self,pid,account_id,app_id):
        with self.lock:
            # Revalidate before persistence; frontend must also verify Steam's exact wrapper ownership.
            self.payload(pid,account_id)
            saved=self.store.load()[pid];game=self.app.library.get(saved['game_id']) or {}   # {}: a standalone client has no library game
            entry=self.app.catalog.get_many([game.get('catalog_id')]).get(game.get('catalog_id')) or {}
            base_ids={int(v)&0xffffffff for v in (game.get('steam_appid'),entry.get('steam_appid')) if isinstance(v,int) and not isinstance(v,bool)}
            if app_id in base_ids: raise ValueError(tr('Le raccourci du jeu de base doit être préservé', 'The base game’s shortcut must be preserved'))
            if isinstance(app_id,bool) or not isinstance(app_id,int) or not 0x80000000<=app_id<=0xffffffff: raise ValueError(tr('Raccourci Steam invalide', 'Invalid Steam shortcut'))
            with self.store.lock:
                state=self.store.load();row=state[pid];shortcuts=row.setdefault('shortcuts',{})
                previous=shortcuts.get(str(account_id))
                if len(shortcuts)>=32 and str(account_id) not in shortcuts: raise ValueError(tr('Trop de comptes associés', 'Too many associated accounts'))
                if any(other!=pid and (value.get('shortcuts') or {}).get(str(account_id))==app_id for other,value in state.items()): raise ValueError(tr('Raccourci déjà utilisé', 'Shortcut already in use'))
                if previous and previous!=app_id: raise ValueError(tr('Un raccourci est déjà associé ; vérifier Steam avant de le remplacer', 'A shortcut is already associated; check Steam before replacing it'))
                shortcuts[str(account_id)]=app_id;row.setdefault('pending_shortcuts',{}).pop(str(account_id),None);self.store.save(state)
            return {'ok':True,'app_id':app_id}
