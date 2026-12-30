"""Crash-recoverable update overlays and optional rollback snapshots.

The public manager remains stable; implementation is split into storage planning,
transaction/recovery, and snapshot concerns.
"""
from __future__ import annotations
import threading
from pathlib import Path

from .update_safety_shared import RESERVE_BYTES, MAX_OVERLAY_ENTRIES
from .update_safety_storage import UpdateSafetyStorageMixin
from .update_safety_overlay import UpdateSafetyOverlayMixin
from .update_safety_snapshots import UpdateSafetySnapshotMixin
from .update_safety_manifest import UpdateSafetyManifestMixin
from .update_safety_move import UpdateSafetyMoveMixin
from .update_safety_retire import UpdateSafetyRetireMixin

class UpdateSafetyManager(
    UpdateSafetyManifestMixin,
    UpdateSafetyMoveMixin,
    UpdateSafetyRetireMixin,
    UpdateSafetySnapshotMixin,
    UpdateSafetyOverlayMixin,
    UpdateSafetyStorageMixin,
):
    def __init__(self, root, logs=None):
        self.root = Path(root)
        self.active = self.root / "active"
        self.snapshots = self.root / "snapshots"
        self.orphaned = self.root / "orphaned"
        self.manifests = self.root / "manifests"
        self.logs = logs
        # Manifests from different games can be committed concurrently.  Their
        # summary index is one shared file, so serialize read/modify/write cycles.
        self._manifest_lock = threading.RLock()
        for p in (self.active, self.snapshots, self.orphaned, self.manifests):
            p.mkdir(parents=True, exist_ok=True)
        self._target_busy = set()
        self._target_busy_lock = threading.Lock()
        self.last_recovered = self.recover_active()

    def _log(self, level, msg):
        if self.logs:
            self.logs.add(level, msg)

__all__ = ["UpdateSafetyManager", "RESERVE_BYTES", "MAX_OVERLAY_ENTRIES"]
