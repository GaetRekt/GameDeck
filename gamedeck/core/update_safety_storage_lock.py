from pathlib import Path
from .i18n import tr


class UpdateSafetyStorageLockMixin:
    def _target_enter(self,target):
        key=str(Path(target).resolve())
        with self._target_busy_lock:
            if key in self._target_busy:raise RuntimeError(tr('Une autre mise à jour modifie déjà ce dossier', 'Another update is already changing this folder'))
            self._target_busy.add(key)
        return key

    def _target_leave(self,key):
        with self._target_busy_lock:self._target_busy.discard(str(key))
