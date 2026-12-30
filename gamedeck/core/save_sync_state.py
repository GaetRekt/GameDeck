"""Save-sync state facade: path policy, inventory and crash recovery."""
import os
import shutil
from pathlib import Path

from .save_sync_paths import SaveSyncPathMixin
from .save_sync_inventory import SaveSyncInventoryMixin


class SaveSyncStateMixin(SaveSyncInventoryMixin, SaveSyncPathMixin):
    @staticmethod
    def _remove_path(path):
        try:
            if path.is_dir() and not path.is_symlink():
                shutil.rmtree(path, ignore_errors=True)
            else:
                path.unlink(missing_ok=True)
        except OSError:
            pass

    def _recover_interrupted_restore(self, save):
        save = Path(save)
        if hasattr(self, '_storage_available') and not self._storage_available(save):
            return False
        parent = save.parent
        if not parent.exists():
            return False
        prefix = f'.{save.name}.gd-old-'
        try:
            candidates = sorted((p for p in parent.iterdir() if p.name.startswith(prefix)), key=lambda p: p.name, reverse=True)
        except OSError:
            return False
        if not candidates:
            return False
        if save.exists():
            for old in candidates:
                self._remove_path(old)
            return False
        chosen = candidates[0]
        try:
            os.replace(chosen, save)
            if self.user:
                self.user.own(save, recursive=save.is_dir())
        except OSError as e:
            self._log('warning', f'saves: récupération restauration interrompue impossible pour {save}: {e}')
            return False
        for old in candidates[1:]:
            self._remove_path(old)
        self._log('warning', f'saves: restauration interrompue récupérée pour {save}')
        return True
