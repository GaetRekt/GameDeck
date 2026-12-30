"""Leftover private launcher spaces: listed and deleted by id only, never by path."""
from .common import to_thread as _t


class CommunitySpacesRpcMixin:
    async def get_community_spaces(self): return await _t(self._community_call, 'spaces')

    async def delete_community_space(self, space_id: str): return await _t(self._community_call, 'delete_space', space_id)
