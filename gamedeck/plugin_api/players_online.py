"""« N joueurs en ligne » on a game's page (Steam's public count, kept ten minutes per game)."""
from .common import to_thread as _t


class PlayersOnlineRpcMixin:
    async def get_players_online(self, app_id: int):
        if self.app is None or not app_id:
            return {'ok': False}
        from ..core.steam_players_online import players_online_reply
        return await _t(lambda: players_online_reply(self.app.settings.get(), app_id))
