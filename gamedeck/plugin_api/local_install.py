"""Install a game from a file the user already has (USB stick, drive, home folder); see core/local_payload."""
from .common import to_thread as _t


class LocalInstallRpcMixin:
    async def local_install_inspect(self, path: str = ''):
        if self.app is None: return self._backend_unavailable()
        from ..core.local_payload import inspect, start_folder
        return await _t(inspect, self.app.home, path) if path else {'ok': True, 'start': await _t(start_folder, self.app.home)}

    async def install_local_file(self, path: str, title: str = '', options: dict = None):
        if self.app is None: return self._backend_unavailable()
        from ..core.local_payload import start
        return await _t(start, self.app, path, title, options)
