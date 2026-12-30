"""Decky RPC surface grouped by domain.

Methods intentionally keep their historical names/signatures so the frontend and
third-party tooling do not observe the internal split.
"""
from .common import to_thread as _t
from ..core.i18n import tr


class PluginUpdateRpcMixin:
    def _updater_or_error(self):
        return self.updater if self.updater else None

    def _manual_plugin_update_safe(self):
        # Update/rollback are deliberate recovery surfaces when the backend failed to
        # boot. Keep them usable in those error stages, while still refusing a live
        # tree swap during normal startup or an active game/transfer.
        if self.app is None:
            stage = str((getattr(self, '_bootstrap', {}) or {}).get('stage') or '')
            if stage in {'import-error', 'construct-error', 'provider-error', 'start-error'}:
                return True, ''
            return False, tr('Le Catalogue démarre encore', 'The Catalog is still starting')
        return self._auto_update_safe()

    async def get_plugin_update_status(self):
        u = self._updater_or_error()
        if not u:
            return {'ok': False, 'error': tr('Module de mise à jour indisponible', 'Update module unavailable'), **self._update_boot}
        return {**(await _t(u.status)), 'boot': self._update_boot}

    async def configure_plugin_update(self, config: dict):
        u = self._updater_or_error()
        if not u:
            return {'ok': False, 'error': tr('Module de mise à jour indisponible', 'Update module unavailable')}
        result = await _t(u.configure, config or {})
        if result.get('ok') is not False:
            self._ensure_auto_update_task()
        return result

    async def check_plugin_update(self, force: bool = True):
        u = self._updater_or_error()
        return await _t(u.check, bool(force)) if u else {'ok': False, 'error': tr('Module de mise à jour indisponible', 'Update module unavailable')}

    async def install_plugin_update(self, tag: str = ''):
        u = self._updater_or_error()
        if not u:
            return {'ok': False, 'error': tr('Module de mise à jour indisponible', 'Update module unavailable')}
        # Manual updates obey the same operation boundary as unattended updates.
        # The updater itself repeats this check at the actual swap boundary to close
        # the download/verification race.
        self._update_log('info', f'mise à jour manuelle demandée : {str(tag or "latest")[:80]}')
        safe, why = await _t(self._manual_plugin_update_safe)
        if not safe:
            self._update_log('info', f'mise à jour manuelle différée : {why}')
            return {'ok': False, 'deferred': True, 'error': tr(f'Mise à jour différée : {why}', f'Update postponed: {why}')}
        r = await _t(u.install, str(tag or ''))
        self._update_log('info' if r.get('ok') else 'warning', f"mise à jour manuelle résultat : {r.get('installed') or r.get('error') or 'inconnu'}")
        if r.get('ok') and u.config().get('auto_restart') is not False:
            r['decky_reload'] = await _t(self._schedule_decky_reload, 4, 'mise à jour manuelle')
        return r

    async def get_plugin_update_progress(self):
        u = self._updater_or_error()
        return u.state() if u else {'phase': 'unavailable'}

    async def rollback_plugin_update(self):
        u = self._updater_or_error()
        if not u:
            return {'ok': False, 'error': tr('Module de mise à jour indisponible', 'Update module unavailable')}
        safe, why = await _t(self._manual_plugin_update_safe)
        if not safe:
            return {'ok': False, 'deferred': True, 'error': tr(f'Rollback différé : {why}', f'Rollback postponed: {why}')}
        r = await _t(u.rollback, 'manuel')
        if r.get('ok') and u.config().get('auto_restart') is not False:
            r['decky_reload'] = await _t(self._schedule_decky_reload, 4, 'rollback manuel')
        return r

    async def reload_decky_loader(self):
        return await _t(self._schedule_decky_reload, 2.5, 'demande utilisateur')
