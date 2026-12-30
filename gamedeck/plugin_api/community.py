"""Community-launcher RPC: IDs only; no client-supplied path, recipe or command."""
from .common import to_thread as _t; from ..core.i18n import tr

class CommunityRpcMixin:
    async def get_community_launcher_catalog(self, force: bool = False):
        from ..core.community_registry import listing
        if self.app is None:return {'ok':False,'items':[],'error':tr('Le Catalogue ne répond pas encore', 'The Catalog is not answering yet')}
        return await _t(listing,self.app,force)

    async def resolve_community_launcher_base(self, launcher_id: str, base_key: str):
        from ..core.community_base_identity import resolve_base
        if self.app is None:return {'ok':False,'error':tr('Le Catalogue ne répond pas encore', 'The Catalog is not answering yet')}
        return await _t(resolve_base,self.app,launcher_id,base_key)

    def _community_call(self, method, *args):
        from ..core.community_access import call
        return call(self.app,self._game_mutation_lock,method,*args)

    async def get_community_launchers(self): return await _t(self._community_call,'listing')
    async def get_community_launcher_context(self, app_id: int): return await _t(self._community_call,'context',app_id)
    async def configure_community_launcher(self, launcher_id: str, game_id: str):
        app=self.app;result=await _t(self._community_call,'configure',launcher_id,game_id)
        if launcher_id in ('cb-launcher','plutonium') and result.get('ok'):
            from ..domains.community_modes import ensure_ready
            ready=await ensure_ready(app) if not getattr(self,'_unloading',False) and self.app is app else False
            if not ready or getattr(self,'_unloading',False) or self.app is not app:
                return {'ok':False,'error':tr('Client préparé ; choix Solo/Multijoueur indisponible. Réessayer avant de créer le raccourci.', 'Client prepared; Solo/Multiplayer choice unavailable. Try again before creating the shortcut.')}
        return (await _t(self._community_call,'refresh',result.get('pair_id')) and result) if result.get('ok') else result  # Existing shortcuts get the launcher of the new configuration.
    async def remove_community_launcher(self, pair_id: str, account_id: int): return await _t(self._community_call,'remove',pair_id,account_id)
    async def get_community_launcher_payload(self, pair_id: str, account_id: int): return await _t(self._community_call,'payload',pair_id,account_id)
    async def set_community_launcher_shortcut(self, pair_id: str, account_id: int, app_id: int): return await _t(self._community_call,'set_shortcut',pair_id,account_id,app_id)
    async def get_community_orphans(self): return await _t(self._community_call,'orphans')
    async def get_community_launcher_plays(self, game_id: str, account_id: int): return await _t(self._community_call,'plays',game_id,account_id)
    async def get_community_launcher_shortcuts(self, account_id: int): return await _t(self._community_call,'shortcuts',account_id)
    # The repair pass of the pictures: GameDeck's own shortcuts of one account, and the icon one of them is missing.
    async def get_artwork_fit_targets(self, account_id: int): return await _t(self._community_call,'fit_targets',account_id)
    async def get_shortcut_icon(self, account_id: int, app_id: int): return await _t(self._community_call,'shortcut_icon',account_id,app_id)
    async def claim_community_launcher_shortcut(self, pair_id: str, account_id: int): return await _t(self._community_call,'claim_shortcut',pair_id,account_id)
    async def release_community_launcher_shortcut(self, pair_id: str, account_id: int, claim_id: str): return await _t(self._community_call,'release_shortcut',pair_id,account_id,claim_id)
