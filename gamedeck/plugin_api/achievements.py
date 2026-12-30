"""Achievements of GameDeck's games without Steam: one game for its page, all of them for the home screen."""
from .common import to_thread as _t
from ..core.i18n import tr


def _down():
    return {'ok': False, 'error': tr('Le Catalogue ne répond pas encore', 'The Catalog is not answering yet')}


class AchievementsRpcMixin:
    async def get_game_achievements(self, app_id: int):
        from ..domains.achievement_sessions import game_achievements
        return await _t(game_achievements, self.app, app_id) if self.app is not None and app_id else ({'ok': True, 'record': None} if self.app is not None else _down())

    async def get_achievements_index(self):
        from ..domains.achievement_sessions import achievements_index
        return await _t(achievements_index, self.app) if self.app is not None else _down()
