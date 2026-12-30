"""Certification-specific Decky RPC surface."""
from .common import to_thread as _t


class CertificationRpcMixin:
    async def certification_start(self, frontend=None):
        if self.app is None: return self._backend_unavailable()
        return await self.app.certification_start(frontend if isinstance(frontend, dict) else None)

    async def certification_refresh_auto(self, frontend=None, run_id: str = ''):
        if self.app is None: return self._backend_unavailable()
        return await self.app.certification_refresh_auto(frontend if isinstance(frontend, dict) else None, run_id)

    async def certification_status(self, run_id: str = ''):
        if self.app is None: return self._backend_unavailable()
        return await _t(self.app.certification_status, run_id)

    async def certification_authorize(self, step_id: str, run_id: str = ''):
        if self.app is None: return self._backend_unavailable()
        return await _t(self.app.certification_authorize, step_id, run_id)

    async def certification_validate(self, step_id: str, result: str, frontend=None, run_id: str = ''):
        if self.app is None: return self._backend_unavailable()
        return await _t(self.app.certification_validate, step_id, result, frontend if isinstance(frontend, dict) else None, run_id)

    async def certification_retest(self, step_id: str, run_id: str = ''):
        if self.app is None: return self._backend_unavailable()
        return await _t(self.app.certification_retest, step_id, run_id)
