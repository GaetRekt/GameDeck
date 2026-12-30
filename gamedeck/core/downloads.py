"""Public download manager facade.

The import surface is intentionally stable; state and transport live in bounded
mixins so the Decky RPC layer and existing tests keep using ``DownloadManager``.
"""
from pathlib import Path
import threading

from .download_common import DownloadCancelled, DownloadInterrupted, FINISHED, file_digest, parse_checksum
from .download_state import DownloadStateMixin
from .download_transport import DownloadTransportMixin
from .store import JsonStore; from .i18n import tr


class DownloadManager(DownloadTransportMixin, DownloadStateMixin):
    KEEP_FINISHED = 40

    def __init__(self, path, directory, aria2_resolver=None, user_context=None, logs=None):
        self.store = JsonStore(path, [], records=True)
        self.aria2_resolver = aria2_resolver
        self.user,self.logs = user_context,logs
        self.directory = Path(directory)
        if self.user:
            self.user.ensure_dir(self.directory)
        else:
            self.directory.mkdir(parents=True, exist_ok=True)
        self.processes = {};self._process_lock=threading.Lock()
        self._runtime_lock = threading.Lock();self._runtime_generation = 0;self._runtime_active = True
        self.recovery_error = ''
        self._recover_interrupted()

    def _log(self,level,message):
        if self.logs:
            try:self.logs.add(level,message)
            except Exception:pass

    def runtime_token(self):
        with self._runtime_lock:
            if not self._runtime_active: raise DownloadInterrupted(tr("Le Catalogue est en cours d’arrêt", 'The Catalog is shutting down'))
            return self._runtime_generation

    def shutdown_requested(self, token=None):
        with self._runtime_lock:
            return not self._runtime_active or (token is not None and token != self._runtime_generation)

    def resume_runtime(self):
        with self._runtime_lock: self._runtime_active = True

    def request_shutdown(self):
        with self._runtime_lock:
            self._runtime_active = False;self._runtime_generation += 1
        with self._process_lock: processes=list(self.processes.values())
        for proc in processes:
            if proc and proc.returncode is None:
                try: proc.terminate()
                except (ProcessLookupError, RuntimeError): pass

__all__ = [
    "DownloadCancelled", "DownloadInterrupted", "DownloadManager", "FINISHED", "file_digest", "parse_checksum",
]
