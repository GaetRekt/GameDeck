"""Owned mode-picker lifecycle; local files only, independent of catalogue network loading."""
import asyncio
from pathlib import Path
from ..core.unclean_marks import before_mode
from ..core.launch_mode_endpoint_process import spawn_endpoint
from ..core.launch_mode_requests import ModeRequests
from ..core.launch_mode_session_state import ModeSessionState
from ..core.launch_mode_socket import ModeSocketServer
from ..core.runners import find_executable


class LaunchModeService:
    def __init__(self, app, *, factory=spawn_endpoint):
        self.app, self.factory = app, factory
        from ..core.community_access import mode_game
        self.sessions = ModeSessionState(lambda game_id:mode_game(app,game_id), app.catalog.by_appid)
        from ..core.community_join import joinable
        self.requests = ModeRequests(self.sessions.game, offers=lambda game_id: joinable(app, game_id))
        self.server = ModeSocketServer(self.requests, self._emit, app.user.uid)
        self.endpoint, self.worker, self.task = None, None, None
        self.stopping, self.active, self.error = False, False, ''
        self.runtime = Path(app.user.runtime)
        self.python = find_executable('python3', app.home)

    def launch(self):
        if self.task is None and not self.stopping:
            self.task = asyncio.create_task(self._start(), name='gamedeck-launch-modes')

    def _late_endpoint(self, worker):
        if not worker.cancelled():
            try:
                endpoint = worker.result()
                if self.stopping and endpoint is not None:endpoint.close()
            except Exception:pass

    def _create_endpoint(self):
        endpoint = self.factory(self.runtime, self.app.user.uid, self.app.user.gid, self.python, self.app.home)
        # Cleanup must survive even if the asyncio loop has already shut down.
        if self.stopping:
            endpoint.close()
            return None
        return endpoint

    async def _start(self):
        try:
            if not self.python or not callable(getattr(self.app, 'event_emitter', None)):
                self.error = 'mode_service_unavailable'
                return
            self.worker = asyncio.create_task(asyncio.to_thread(self._create_endpoint))
            self.worker.add_done_callback(self._late_endpoint)
            endpoint = await asyncio.shield(self.worker)
            if self.stopping or endpoint is None:
                if endpoint is not None:endpoint.close()
                return
            self.endpoint = endpoint
            await self.server.start(endpoint.listener)
            if self.stopping:
                await self.server.stop()
                endpoint.close()
                return
            self.active = True
        except asyncio.CancelledError:
            self.signal_stop()
            if self.endpoint is not None:self.endpoint.close()
            raise
        except Exception as exc:
            self.error = 'mode_service_unavailable'
            if self.endpoint is not None:self.endpoint.close()
            # No path, token or remote metadata in lifecycle logs.
            self.app.logs.add('warning', 'Choix du mode indisponible : '+type(exc).__name__)

    async def _emit(self, name, payload):
        if name == 'gamedeck_launch_mode_requested':
            row = self.requests.pending.get(payload['token'])
            if row is None or self.stopping:return
            gid, token = row['game_id'], row['token']
            self.sessions.requested(gid, token)
            def done(future):
                if not future.cancelled():
                    result = future.result()
                    if result.get('cancelled'):self.sessions.closed(gid, token, result)
                    else:self.sessions.selected(gid, token, result.get('mode'))
            row['future'].add_done_callback(done)
        await self.app.event_emitter(name, payload)

    async def respond(self, token, game_id, revision, mode):
        if mode: await asyncio.to_thread(before_mode, self.app, game_id)  # No « safe mode ? » box
        result = await self.requests.respond(token, game_id, revision, mode)
        if result.get('ok'):self.sessions.selected(game_id, token, mode)
        return result

    def signal_stop(self):
        self.stopping, self.active = True, False
        self.requests.stop()

    async def stop(self):
        self.signal_stop()
        try:
            if self.task is not None and not self.task.done():
                self.task.cancel()
                await asyncio.gather(self.task, return_exceptions=True)
            if self.worker is not None and not self.worker.done():
                self.worker.cancel()  # Thread cleanup uses _create_endpoint's stop check.
                await asyncio.gather(self.worker, return_exceptions=True)
            await self.server.stop()
        finally:
            if self.endpoint is not None:self.endpoint.close()

    def status(self):
        return {'active': self.active, 'error': self.error, 'requests': len(self.requests.pending),
                'inspections': len(self.requests.workers), **self.sessions.counts()}


def start_launch_modes(app):
    service = LaunchModeService(app)
    app.launch_modes = service
    # Steam wrapper generation reads this local readiness only, never remote capabilities.
    app.steam.launch_modes = service
    service.launch()
    return service
