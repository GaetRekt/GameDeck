"""Standalone community clients: the acquisition « Installer » started, read and stopped by pair."""
from .common import to_thread as _t


class CommunityStandaloneRpcMixin:
    async def get_community_standalone_job(self, pair_id: str): return await _t(self._community_call, 'standalone_job', pair_id)

    async def cancel_community_standalone_job(self, pair_id: str): return await _t(self._community_call, 'standalone_cancel', pair_id)
