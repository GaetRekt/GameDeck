"""Unified catalogue façade.

The public import surface remains stable:
    from gamedeck.core.catalog import CatalogService, normalize_title, stable_catalog_id

Implementation is split by responsibility so provider sync/merge, metadata writes,
runtime indexes and read/reconcile logic can evolve independently without growing a
single 1k+ line class again.
"""
import time  # compatibility: tests/tools monkeypatch gamedeck.core.catalog.time.time
import threading

from .store import JsonStore
from .catalog_common import normalize_title, stable_catalog_id, _jcopy, _locked
from .catalog_read import CatalogReadMixin
from .catalog_sync import CatalogSyncMixin
from .catalog_merge import CatalogMergeMixin
from .catalog_metadata import CatalogMetadataMixin
from .catalog_steam_batch import CatalogSteamBatchMixin
from .catalog_runtime import CatalogRuntimeMixin


class CatalogService(
    CatalogReadMixin,
    CatalogSyncMixin,
    CatalogMergeMixin,
    CatalogMetadataMixin,
    CatalogSteamBatchMixin,
    CatalogRuntimeMixin,
):
    """Persistent unified catalogue.

    Provider rows are metadata only. Installation still goes through the normal
    provider.resolve -> Installer pipeline, so catalogue sync never executes
    source-supplied commands.
    """

    SCHEMA = 1
    SOURCE_MODEL_REVISION = 129

    def __init__(self, path, providers, library, logs):
        self.store = JsonStore(path, {
            "schema": self.SCHEMA,
            "synced_at": 0,
            "games": [],
            "providers": {},
        })
        self.providers = providers
        self.library = library
        self.logs = logs
        # Small commit-only barrier shared with plugin teardown. Long catalogue
        # parsing never holds it; only final persistent mutations do. stop() can
        # therefore drain an in-flight commit without waiting for network/merge work.
        self.commit_lock = threading.RLock()
        self._session_started = {}
        from .catalog_updates_follow import follow_saves
        follow_saves(self)  # the summary of updates follows each save instead of re-reading the catalogue
        from .memory_forget import forget_with
        forget_with(self._forget_compact)  # The compact rows kept for the interface, before the heap is trimmed
