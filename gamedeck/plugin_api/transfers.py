"""Decky RPC surface grouped by domain.

Methods intentionally keep their historical names/signatures so the frontend and
third-party tooling do not observe the internal split.
"""
from .common import to_thread as _t; from ..core.i18n import tr, shown_rows


class TransferRpcMixin:
    async def get_downloads(self): return [] if self.app is None else shown_rows(await _t(self.app.downloads.list))

    async def cancel_download(self, download_id: str): return await self.app.downloads.cancel(download_id)

    async def get_torrents(self): return await _t(self.app.qbit.list)

    async def get_torrent_jobs(self):
        if self.app is None: return []
        from ..domains.install_next_method import keep_loop; keep_loop(self.app); from ..core.staging_release import sweep_soon; await _t(sweep_soon, getattr(self.app, 'torrent_pipeline', None))  # a torrent left without a source asks for the next way; a cancelled transfer's folder still in use at its cancel is given back
        return await _t(self.app.torrent_jobs)

    async def get_steam_downloads_feed(self): return await _t(self.app.steam_downloads_feed)

    async def analyze_torrent_job(self, job_id: str): return await _t(self.app.torrent_analyze, job_id)

    async def install_torrent_job(self, job_id: str, candidate: str = '', runner: str = 'auto', compat_tool: str = ''):
        return await _t(self.app.torrent_install, job_id, candidate, runner, compat_tool)

    async def resume_lost_direct_jobs(self):  # Direct downloads whose temporary link a reload dropped
        from ..domains.direct_resume_after_reload import resume_lost_direct_jobs as run; return {'ok': False, 'deferred': True, 'resumed': []} if self.app is None else await run(self.app)
    async def continue_requested_install(self, job_id: str):
        from ..services.requested_install import continue_requested_install
        return await _t(continue_requested_install, self.app, job_id)

    async def finalize_torrent_job(self, job_id: str, candidate: str = '', runner: str = ''):
        return await _t(self.app.torrent_finalize, job_id, candidate, runner)

    async def stop_torrent_installer(self, job_id: str):
        from ..core.inno_stop import stop_installer
        return await _t(stop_installer, self.app.torrent_pipeline, job_id)

    async def pause_torrent_job(self, job_id: str): return await _t(self.app.torrent_pause_user, job_id)

    async def resume_torrent_job(self, job_id: str): from ..domains.direct_resume_after_reload import resume_or_ask_again;return await resume_or_ask_again(self.app, job_id, lambda: _t(self.app.torrent_resume_user, job_id))

    async def retry_direct_job(self, job_id: str):
        if self.app is None:return self._backend_unavailable()
        return await _t(self.app.torrent_pipeline.retry_direct, job_id)

    async def cancel_torrent_job(self, job_id: str, delete_files: bool = False): return await _t(self.app.torrent_cancel, job_id, bool(delete_files))

    async def test_qbittorrent(self): return await _t(self.app.qbit.test)

    async def configure_qbittorrent(self, config: dict): return await _t(self.app.configure_qbittorrent, config)

    async def add_magnet(self, magnet: str): return await _t(self.app.qbit.add, magnet)

    async def phone_download_start(self, provider_id: str, source_id: str, variant_id: str, source_hint=None):
        """QR session for a download method that may need a human step. The method is looked up again by the backend,
        with the same release hint as the method list: nothing the client says about its links is used."""
        if self.app is None: return {'ok': False, 'error': tr('Le Catalogue ne répond pas encore', 'The Catalog is not answering yet')}
        from ..providers.gsh_release_context import listed_with_alternatives
        variant, others = await listed_with_alternatives(self.app.providers, provider_id, source_id, variant_id, source_hint)
        return await _t(self.app.phone_download_start, provider_id, variant_id, variant, others)

    async def phone_download_step(self, values: dict = None):
        """The open human step, operated from the console with the pad instead of the phone."""
        if self.app is None: return {'ok': False, 'error': tr('Le Catalogue ne répond pas encore', 'The Catalog is not answering yet')}
        return await _t(self.app.phone_download_step, values)

    async def add_torrent_file(self, path: str): return await _t(self.app.qbit.add_file, path)

    async def qbit_manager_status(self):
        if self.app is None: return self._backend_unavailable()
        return await _t(self.app.qbit_manager.status)

    async def qbit_manager_install(self, source: str = 'auto'):
        if self.app is None: return self._backend_unavailable()
        return await _t(self.app.qbit_manager.install, source)

    async def qbit_manager_start(self): return await _t(self.app.qbit_manager.start)

    async def qbit_manager_stop(self): return await _t(self.app.qbit_manager.stop)

    async def qbit_manager_uninstall(self, purge: bool = False): return await _t(self.app.qbit_manager.uninstall, bool(purge))

    async def aria2_manager_status(self): return self._backend_unavailable() if self.app is None else await _t(self.app.aria2_manager.status)

    async def aria2_manager_install(self): return await _t(self.app.aria2_manager.install)

    async def aria2_manager_uninstall(self): return await _t(self.app.aria2_manager.uninstall)
