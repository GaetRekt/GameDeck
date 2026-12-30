"""Retain only owned child handles; report actual wrapper exits without PID reuse."""
import threading
from .i18n import tr

HISTORY_LIMIT = 64


class LaunchTrackingMixin:
    def _init_launch_tracking(self):
        self._launch_lock = threading.RLock()
        self._launch_children = {}

    def _reap_launches(self):
        for pid, (key, process) in list(self._launch_children.items()):
            code = process.poll()
            if code is None:
                continue
            self._launch_children.pop(pid, None)
            current = self.last.get(key)
            if current and current.get('pid') == pid:
                current.update(exit_code=code, state='exited', ok=code == 0)
                if code:
                    current['error'] = tr(f'Processus de lancement terminé avec le code {code} — voir son journal', f'Launch process ended with code {code} — see its log')
        while len(self.last) > HISTORY_LIMIT:
            self.last.pop(next(iter(self.last)))

    def _remember_launch(self, key, result, process=None):
        with self._launch_lock:
            self._reap_launches()
            self.last.pop(key, None)
            self.last[key] = dict(result)
            if process is not None and result.get('pid') == process.pid:
                self._launch_children[process.pid] = (key, process)
            self._reap_launches()

    def status(self, game_id):
        with self._launch_lock:
            self._reap_launches()
            result = dict(self.last.get(game_id, {'ok': False, 'state': 'never-launched'}))
            if result.get('pid') in self._launch_children:
                result['state'] = 'running'
            # A live Proton wrapper is not proof of a visible game or online session.
            return result
