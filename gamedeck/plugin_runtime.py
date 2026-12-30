"""Decky plugin updater/runtime helpers kept separate from bootstrap lifecycle."""
import asyncio
import os
import shutil
import subprocess
import time
import decky
from .plugin_auto_update import PluginAutoUpdateMixin
from .core.redaction import redact_text
from .core.process_env import host_env
from .core.i18n import tr

class PluginRuntimeMixin(PluginAutoUpdateMixin):
    def _update_log(self, level, msg):
        try:
            msg = redact_text(msg)
            if self.app is not None:
                self.app.logs.add(level, msg)
            getattr(decky.logger, 'warning' if level != 'info' else 'info')(f'[GameDeck update] {msg}')
        except Exception:
            pass

    def _schedule_decky_reload(self, delay=3.0, reason='mise à jour'):
        """Reload Decky only; never reboot the operating system.

        The restart is scheduled outside PluginLoader's own service cgroup so the RPC
        can return before the loader is stopped.  GameDeck runs with Decky's root
        flag, which is exactly the privilege required for this one system action.
        """
        if os.geteuid() != 0:
            return {'ok': False, 'error': tr('Rechargement Decky automatique disponible uniquement en mode root', 'Automatic Decky reload available only in root mode')}
        systemctl = shutil.which('systemctl')
        if not systemctl:
            return {'ok': False, 'error': tr('systemctl introuvable', 'systemctl not found')}
        delay = max(1.0, min(float(delay or 3.0), 30.0))
        systemd_run = shutil.which('systemd-run')
        try:
            if systemd_run:
                unit = f'gamedeck-decky-reload-{os.getpid()}-{time.time_ns()}'
                r = subprocess.run([systemd_run, '--quiet', '--collect', f'--unit={unit}',
                                    f'--on-active={delay:g}s', systemctl, 'restart', 'plugin_loader.service'],
                                   capture_output=True, text=True, timeout=10, env=host_env())
                if r.returncode == 0:
                    self._update_log('info', f'rechargement Decky programmé dans {delay:g}s ({reason})')
                    return {'ok': True, 'scheduled': True, 'delay': delay, 'scope': 'decky'}
                self._update_log('warning', 'systemd-run: ' + ((r.stderr or r.stdout or '').strip()[-500:]))
            # Fallback for systems without systemd-run: queue the restart directly.
            # --no-block returns as soon as systemd accepted the job, so the RPC has a
            # chance to answer without relying on a child process surviving the service
            # cgroup shutdown.
            r = subprocess.run([systemctl, '--no-block', 'restart', 'plugin_loader.service'],
                               capture_output=True, text=True, timeout=10, env=host_env())
            if r.returncode == 0:
                self._update_log('info', f'rechargement Decky demandé ({reason}, fallback immédiat)')
                return {'ok': True, 'scheduled': True, 'delay': 0, 'scope': 'decky', 'fallback': True}
            return {'ok': False, 'error': redact_text((r.stderr or r.stdout or tr('systemctl restart a échoué', 'systemctl restart failed')).strip())[-500:]}
        except Exception as exc:
            return {'ok': False, 'error': redact_text(f'{type(exc).__name__}: {exc}')} 

    def _init_updater(self):
        Updater = self._get_plugin_updater_class()
        if Updater is None:
            return
        try:
            self.updater = Updater(self.PLUGIN_ROOT, self._decky_path('DECKY_PLUGIN_SETTINGS_DIR'), self.BACKEND_VERSION, self._update_log)
            self.updater.recover_interrupted()
        except Exception as exc:
            self.updater = None
            self._update_boot = {'error': redact_text(f'{type(exc).__name__}: {exc}')}

    def _auto_rollback(self, error):
        if not self.updater:
            return
        try:
            r = self.updater.boot_failed(error)
        except Exception as exc:
            r = {'ok': False, 'error': redact_text(exc)}
        if r.get('auto'):
            self._update_boot = r
            if r.get('ok'):
                self._bootstrap.update(error=tr(f"{self._bootstrap.get('error') or error} · mise à jour annulée automatiquement : "
                                             f"version {r.get('restored')} restaurée, rechargement Decky programmé", f"{self._bootstrap.get('error') or error} · update cancelled automatically: "
                                             f"version {r.get('restored')} restored, Decky reload scheduled"))
                # Boot recovery is reached from Decky's asyncio lifecycle. Do not
                # block that loop on systemd-run/systemctl: schedule the bounded sync
                # helper in a worker thread and let the RPC/bootstrap remain responsive.
                async def _reload_after_rollback():
                    rr = await asyncio.to_thread(self._schedule_decky_reload, 4, 'rollback automatique')
                    if not rr.get('ok'):
                        self._update_log('warning', 'rechargement après rollback: ' + str(rr.get('error') or 'échec'))
                try:
                    # Keep a strong reference so the task is not garbage-collected mid-flight.
                    self._rollback_reload_task = asyncio.get_running_loop().create_task(
                        _reload_after_rollback(), name='gamedeck-rollback-reload'
                    )
                except RuntimeError:
                    # Defensive fallback for non-Decky tooling invoking this helper
                    # without an active event loop.
                    self._schedule_decky_reload(4, 'rollback automatique')
