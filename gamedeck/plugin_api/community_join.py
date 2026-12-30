"""Public servers of a launcher association: listed by association id, joined by an address from that list only."""
from .common import to_thread as _t


class CommunityJoinRpcMixin:
    async def get_community_servers(self, pair_id: str, force: bool = False): return await _t(self._community_call, 'servers', pair_id, force is True)

    async def get_community_server_pings(self, pair_id: str): return await _t(self._community_call, 'pings', pair_id)

    async def get_community_map_pictures(self, pair_id: str, maps: list): return await _t(self._community_call, 'pictures', pair_id, maps)

    async def join_community_server(self, pair_id: str, account_id: int, address: str, player: str = ''):
        # `player`: the name Steam shows for the person, for a game that still has the name it gives everyone.
        # Like every argument of an entry point, it reaches this line as text or as nothing.
        return await _t(self._community_call, 'join', pair_id, account_id, address, player)

    async def find_community_server(self, address: str): return await _t(self._community_call, 'listed', address)
