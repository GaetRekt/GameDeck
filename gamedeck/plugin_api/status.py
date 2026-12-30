"""Decky RPC surface grouped by domain.

Methods intentionally keep their historical names/signatures so the frontend and
third-party tooling do not observe the internal split.
"""
import asyncio; from ..core.i18n import tr
import traceback
from gamedeck import __version__ as BACKEND_VERSION
from .common import to_thread as _t
from ..core.redaction import redact_text
from ..core.runtime_metrics import runtime_snapshot
from .offline_diagnostics import persistent_log_tail, export_offline_diagnostic
class StatusRpcMixin:
    @staticmethod
    def _redact_diag_value(value):
        if isinstance(value, dict):
            return {k: StatusRpcMixin._redact_diag_value(v) for k, v in value.items()}
        if isinstance(value, list):
            return [StatusRpcMixin._redact_diag_value(v) for v in value]
        if isinstance(value, tuple):
            return [StatusRpcMixin._redact_diag_value(v) for v in value]
        if isinstance(value, str):
            return redact_text(value)
        return value

    async def get_backend_diagnostic(self):
        from .boundary import rpc_stats;return self._redact_diag_value({**self._diag(), 'performance': {**await _t(runtime_snapshot, self.app, asyncio.get_running_loop()), 'rpc': rpc_stats()}})
    async def get_status(self):
        if self.app is None:
            return {
                'version': BACKEND_VERSION,
                'backend_ready': False,
                'backend_stage': self._bootstrap.get('stage',''),
                'backend_error': redact_text(self._bootstrap.get('error',tr('Le Catalogue ne répond pas encore', 'The Catalog is not answering yet'))),
            }
        try:
            out = await _t(self.app.status)
            if not isinstance(out, dict): out = {}
            out.update({
                'version': BACKEND_VERSION,
                'backend_ready': bool(self._bootstrap.get('ready')),
                'backend_stage': self._bootstrap.get('stage',''),
                'backend_error': redact_text(self._bootstrap.get('error','')),
            })
            return out
        except Exception as exc:
            self._bootstrap.update(stage='status-error', error=f"{type(exc).__name__}: {exc}", traceback=traceback.format_exc())
            return {
                'version': BACKEND_VERSION,
                'backend_ready': False,
                'backend_stage': 'status-error',
                'backend_error': redact_text(self._bootstrap.get('error','')),
            }

    def _backend_unavailable(self):
        return {
            'ok': False,
            'error': redact_text(self._bootstrap.get('error') or tr('Le Catalogue ne répond pas encore', 'The Catalog is not answering yet')),
            'backend_stage': self._bootstrap.get('stage',''),
            'backend_version': BACKEND_VERSION,
        }
    async def first_run(self):
        if self.app is None: return self._backend_unavailable()
        return await _t(self.app.first_run.run)
    async def diagnose(self):
        if self.app is None: return self._backend_unavailable()
        return await _t(self.app.diagnostics.run)

    async def run_target_smoke(self, mode="wait"):
        if self.app is None: return self._backend_unavailable()
        return await self.app.run_target_smoke() if mode=="wait" else await self.app.run_target_smoke(mode)

    async def get_logs(self):
        return persistent_log_tail(self,self._redact_diag_value) if self.app is None else self.app.logs.list()

    async def log_client(self, message: str = ''):
        """Append one bounded, redacted frontend diagnostic line."""
        if self.app is None: return {'ok': False}
        try: await _t(self.app.logs.add, 'info', 'client: ' + redact_text(str(message)[:2000]))  # Off the event loop
        except Exception: pass
        return {'ok': True}

    async def get_runners(self):
        if self.app is None:
            return {}
        return await _t(self.app.runners.list)

    async def get_compatibility_tools(self): return [] if self.app is None else await _t(self.app.compat.discover)

    async def get_storage_roots(self): return [] if self.app is None else await _t(self.app.storage.roots)

    async def get_controller_state(self):
        if self.app is None:
            return {'ok': False, 'game_active': False, 'active_app_ids': [], 'paused_for_play': []}
        return self.app.controller_state()

    async def get_operation_center(self): return {'ok':False,'items':[],'error':self._backend_unavailable()['error']} if self.app is None else await _t(self.app.operation_center)
    async def get_maintenance_status(self): return {'ok':False,'phase':'idle','kind':'','progress':0,'error':self._backend_unavailable()['error']} if self.app is None else await _t(self.app.maintenance_status)

    async def reconcile_runtime_state(self, limit: int = 60): return {'ok': False, 'items': [], 'error': self._backend_unavailable()['error']} if self.app is None else await self.app.reconcile_runtime_state(limit)

    async def cancel_move(self, job_id: str): return await _t(self.app.move_cancel, job_id)

    async def pairing_start(self, purpose: str, provider_id: str = ''): return await _t(self.app.pairing_start, purpose, provider_id)
    async def get_debrid_status(self): return {'configured': False, 'provider': '', 'name': '', 'set_at': 0} if self.app is None else await _t(self.app.debrid.store.status)   # Never the key
    async def clear_debrid_key(self): return self._backend_unavailable() if self.app is None else await _t(self.app.debrid.store.clear)

    async def pairing_status(self, session_id: str = ''):
        if self.app is None:
            return {'ok': False, 'status': 'none', 'error': self._backend_unavailable()['error']}
        return self.app.pairing_status(session_id)

    async def pairing_stop(self, session_id: str = ''): return await _t(self.app.pairing_stop, session_id)

    async def recover_after_resume(self): return self._backend_unavailable() if self.app is None else await _t(self.app.recover_after_resume)

    async def export_controller_diagnostic(self, frontend=None):
        if self.app is not None:return await _t(self.app.export_controller_diagnostic, frontend if isinstance(frontend, dict) else None)
        return export_offline_diagnostic(self,BACKEND_VERSION,self._redact_diag_value,frontend)

    async def diagnostic_share_start(self, frontend=None): return await _t(self.app.diagnostic_share_start, frontend if isinstance(frontend, dict) else None)

    async def state_backup_create(self): return await _t(self.app.state_backup_create)

    async def state_backup_restore(self, path: str): return await _t(self.app.state_backup_restore, path)

    async def get_dependency_status(self):
        if self.app is None: return {'ok':False,'rows':[],'error':self._backend_unavailable()['error']}
        return await _t(self.app.dependency_status)

    async def get_dependency_jobs(self):
        if self.app is None: return {'ok':False,'jobs':{},'error':self._backend_unavailable()['error']}
        return await _t(self.app.dependency_jobs)

    async def install_dependency(self, dep_id: str): return await _t(self.app.dependency_install, dep_id)

    async def update_dependency(self, dep_id: str): return await _t(self.app.dependency_update, dep_id)

    async def repair_dependency(self, dep_id: str): return await _t(self.app.dependency_repair, dep_id)

    async def get_history(self, limit: int = 200, event: str = '', status: str = '', catalog_id: str = ''): return await _t(self.app.get_history, limit, event, status, catalog_id)

    async def clear_history(self):
        if self.app is None:
            return self._backend_unavailable()
        return await _t(self.app.clear_history)

    async def get_settings(self): return {} if self.app is None else await _t(self.app.settings.public)

    async def update_settings(self, patch: dict): return await _t(self.app.update_settings, patch)
