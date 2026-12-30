"""Runtime snapshot/refresh state helpers for large manifest providers."""
import time


class ManifestRuntimeMixin:
    def catalog_snapshot_rows(self):
        """Borrow normalized GSH rows for an internal read-only catalogue sync."""
        with self._row_cache_lock:
            rows = self._normalized_rows
            self._rows_used_at = time.time()      # See manifest_rows_release
            return rows if isinstance(rows, list) else None

    def _mark_refresh_unchanged(self):
        with self._row_cache_lock:
            self._fetched = time.time();self._search_refresh_diagnostic = {'ok':True,'at':int(self._fetched)}
            self._last_refresh_not_modified = True

    def catalog_refresh_unchanged(self):
        return bool(getattr(self, '_last_refresh_not_modified', False))

    def release_idle_rows(self, now=None):
        from .manifest_rows_release import release_idle_rows
        return release_idle_rows(self, now)


__all__ = ['ManifestRuntimeMixin']
