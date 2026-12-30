"""A game's Proton on its page (the newest GE-Proton proposed, the way back) and the Proton facts of the install window."""
from .common import to_thread as _t
from ..core.i18n import tr


class ProtonChoiceRpcMixin:
    def _proton_choice(self, game_id, which=''):
        from ..core.proton_choice import choice, patch_for
        app = self.app
        if app is None:
            return {'ok': False, 'error': tr('Le Catalogue ne répond pas encore', 'The Catalog is not answering yet')}
        game = app.library.get(game_id) if isinstance(game_id, str) and game_id else None
        if not game:
            return {'ok': False, 'error': tr('Jeu introuvable', 'Game not found')}
        tools = app.compat.discover()
        if not which:
            return {'ok': True, 'choice': choice(game, tools)}
        patch = patch_for(game, tools, which)
        if not patch:
            return {'ok': False, 'error': tr('Ce choix de Proton n’est plus proposé pour ce jeu', 'This Proton choice is no longer offered for this game')}
        from ..core.game_busy import busy_answer
        busy = busy_answer(app, game, 'de changer son Proton')
        if busy:
            return busy
        result = self._update_game(game_id, patch)
        if result.get('ok'):
            result['choice'] = choice(result.get('game') or app.library.get(game_id) or {}, tools)
        return result

    async def get_proton_choice(self, game_id: str): return await _t(self._proton_choice, game_id)

    async def set_proton_choice(self, game_id: str, which: str):
        return await _t(self._proton_choice, game_id, which if which in ('recommended', 'back') else 'none')

    async def get_install_proton_facts(self, steam_appid: int = 0, title: str = '', game_id: str = '', known_protondb: dict = None):
        if self.app is None:
            return {'ok': False}
        from ..core.install_proton_facts import install_facts
        return await _t(install_facts, self.app, steam_appid, str(title or '')[:200], str(game_id or ''), known_protondb if isinstance(known_protondb, dict) else None)
