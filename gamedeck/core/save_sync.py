"""Steam Cloud-like save snapshots for non-Steam games.

The public SaveSync API remains stable while validation/state, snapshot creation
and restore transactions live in focused mixins.
"""
import threading
from pathlib import Path

from .user_context import safe_write_text
from .save_sync_shared import MAX_FILES, MAX_BYTES, KEEP
from .save_sync_state import SaveSyncStateMixin
from .save_sync_backup import SaveSyncBackupMixin
from .save_sync_restore import SaveSyncRestoreMixin

class SaveSync(SaveSyncRestoreMixin, SaveSyncBackupMixin, SaveSyncStateMixin):
    def __init__(self, home, settings, extras, catalog, logs=None, user_context=None):
        self.home = Path(home)
        self.settings = settings
        self.extras = extras
        self.catalog = catalog
        self.logs = logs
        self.user = user_context
        self._lock = threading.RLock()

    def _log(self, level, msg):
        if self.logs:
            self.logs.add(level, msg)

    def _safe_write_text(self, *args, **kwargs):
        # Keep the historical gamedeck.core.save_sync.safe_write_text monkeypatch seam.
        return safe_write_text(*args, **kwargs)

__all__ = ["SaveSync", "MAX_FILES", "MAX_BYTES", "KEEP", "safe_write_text"]
