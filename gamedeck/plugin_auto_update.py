"""Persistent GameDeck auto-update policy, separated from Decky reload mechanics."""
import asyncio
from .plugin_api.common import to_thread as _t
from .plugin_update_retry import FailedInstall
from .core.i18n import tr

class PluginAutoUpdateMixin:
    def _auto_update_safe(self):
        """Do not reload Decky in the middle of a game/download/install operation."""
        app = self.app
        if app is None:
            return False, tr('Le Catalogue démarre encore', 'The Catalog is still starting')
        try:
            with app._controller_lock:
                if app._active_apps:
                    return False, tr('jeu en cours', 'game running')
        except Exception as exc:
            return False, tr(f'état des jeux illisible ({type(exc).__name__})', f'state of the games unreadable ({type(exc).__name__})')
        try:
            active = {'queued','downloading','verifying','installing','extracting','awaiting-finalize','installer-launched'}
            if any(str(x.get('status') or '') in active for x in (app.downloads.list() or [])):
                return False, tr('téléchargement/installation en cours', 'download/install in progress')
            if any(str(x.get('status') or '') in active or x.get('auto_install_starting') for x in (app.torrent_pipeline.list(False) or [])):
                return False, tr('torrent/installation en cours', 'torrent/install in progress')
        except Exception as exc:
            return False, tr(f'état des téléchargements illisible ({type(exc).__name__})', f'state of the downloads unreadable ({type(exc).__name__})')
        try:
            jobs = app.catalog_jobs() or {}
            for key in ('sync','enrich','metadata'):
                if str((jobs.get(key) or {}).get('phase') or '') in {'starting','running','syncing','enriching','metadata'}:
                    return False, tr('maintenance catalogue en cours', 'catalogue maintenance in progress')
        except Exception as exc:
            return False, tr(f'état de maintenance illisible ({type(exc).__name__})', f'maintenance state unreadable ({type(exc).__name__})')
        try:
            refresh = getattr(app, '_source_refresh_thread', None)
            if refresh is not None and refresh.is_alive():
                return False, tr('rafraîchissement de source en cours', 'source refresh in progress')
            if getattr(getattr(app, 'move_manager', None), '_active_moves', None):
                return False, tr('déplacement de jeu en cours', 'game move in progress')
        except Exception as exc:
            return False, tr(f'état des opérations illisible ({type(exc).__name__})', f'state of the operations unreadable ({type(exc).__name__})')
        return True, ''

    def _ensure_auto_update_task(self):
        """Ensure the persistent updater loop exists once the backend is ready.

        Settings can enable automatic checks/reloads after startup, so this must not
        rely solely on the initial boot path.
        """
        if not self.updater or not self.app or not self._bootstrap.get('ready'):
            return False
        task = self._auto_update_task
        if task is None or task.done():
            self._auto_update_task = asyncio.create_task(self._auto_plugin_update(), name='gamedeck-plugin-auto-update')
            return True
        return False

    async def _auto_plugin_update(self):
        """Persistent backend auto-updater; independent from the QAM panel.

        The loop wakes every minute, while PluginUpdater.check() itself caps network
        discovery to once every six hours.  This keeps setting changes/idle transitions
        responsive without polling Gitea/GitHub every minute. A signed update is installed only when
        GameDeck is idle.  Root auto-install deliberately requires Ed25519 authenticity;
        a SHA-256 companion alone is sufficient for a *manual* install, not unattended
        execution of new privileged code.
        """
        await asyncio.sleep(8)
        announced = deferred = ''
        failed = FailedInstall()
        while True:
            try:
                u = self.updater
                if not u:
                    return
                cfg = await _t(u.public_config)
                pending = await _t(u.pending)
                if pending and pending.get('version'):
                    # The files are already swapped. Never reinstall the same release
                    # while the old process is still running. If automatic Decky reload
                    # was enabled later, honour it as soon as the session is idle.
                    if cfg.get('auto_restart') is not False:
                        safe, why = await _t(self._auto_update_safe)
                        if safe:
                            rr = await _t(self._schedule_decky_reload, 4, 'activation de mise à jour en attente')
                            if rr.get('ok'):
                                self._update_log('info', 'rechargement Decky programmé pour activer la mise à jour')
                                # Keep the loop alive until Decky actually stops us. If a
                                # scheduler accepts the request but the reload never occurs,
                                # the pending update is retried rather than forgotten forever.
                                await asyncio.sleep(90)
                                continue
                        elif why != deferred:
                            self._update_log('info', f'rechargement différé : {why}')
                            deferred = why
                    await asyncio.sleep(60)
                    continue
                if cfg.get('configured') and cfg.get('auto_check') is not False:
                    result = await _t(u.check, False)
                    if result.get('ok') and result.get('update_available'):
                        latest = result.get('latest') or {}
                        tag = str(latest.get('tag') or latest.get('version') or '')
                        if tag and tag != announced:
                            self._update_log('info', f"mise à jour {latest.get('version') or '?'} disponible")
                            announced = tag
                        if cfg.get('auto_install') and await _t(u.is_rejected, latest.get('version') or tag):
                            if deferred != f'rejected:{tag}':
                                self._update_log('warning', f"installation automatique ignorée : {latest.get('version')} a déjà échoué au démarrage (installation manuelle possible)")
                                deferred = f'rejected:{tag}'
                        elif cfg.get('auto_install'):
                            if latest.get('integrity') != 'signature':
                                if deferred != 'signature':
                                    self._update_log('warning', 'installation automatique ignorée : signature Ed25519 requise en mode root')
                                    deferred = 'signature'
                            elif not failed.holds(what := (tag, cfg.get('repo'), cfg.get('public_key'))):
                                safe, why = await _t(self._auto_update_safe)
                                if safe:
                                    r = await _t(u.install, str(latest.get('tag') or ''))
                                    if r.get('ok'):
                                        self._update_log('info', f"version {r.get('installed')} installée automatiquement")
                                        if cfg.get('auto_restart') is not False:
                                            rr = await _t(self._schedule_decky_reload, 4, 'mise à jour automatique')
                                            if rr.get('ok'):
                                                self._update_log('info', 'rechargement Decky programmé après mise à jour automatique')
                                        # The next iteration observes updater.pending(). This
                                        # matters when auto_restart is disabled now and enabled
                                        # later, and also retries a reload that was scheduled but
                                        # never executed.
                                        await asyncio.sleep(60)
                                        continue
                                    if r.get('deferred'):
                                        reason = str(r.get('error') or 'GameDeck est occupé')
                                        if reason != deferred:
                                            self._update_log('info', reason)
                                            deferred = reason
                                    elif not r.get('busy') and failed.note(what):
                                        self._update_log('warning', f"installation automatique échouée : {r.get('error') or 'erreur'} · nouvel essai dans 15 min, puis de plus en plus tard")
                                elif why != deferred:
                                    self._update_log('info', f'installation automatique différée : {why}')
                                    deferred = why
                await asyncio.sleep(60)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self._update_log('warning', f'auto-update: {type(exc).__name__}: {exc}')
                await asyncio.sleep(5 * 60)
