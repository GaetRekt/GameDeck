"""Thread-safe batching for bulk Steam/external metadata matching."""
from __future__ import annotations
import threading
import time
class MetadataMatchBatch:
    """Own pending catalog patches and scan-memory writes for one metadata job.

    Store and SGDB/external lanes may flush concurrently. The complete snapshot/write
    cycle is serialized so distinct batches cannot race on catalog/cache files.
    """

    def __init__(self, app):
        self.app = app
        self.job = app._metadata_job
        self.mu = threading.RLock()
        self.flush_mu = threading.Lock()
        self.pending = {}
        self.scanned = {}
        self.updated = set(self.job.get('updated_ids') or [])
        self.last_flush = time.monotonic()
        # Each flush rewrites the whole catalog.json (tens of MiB, seconds of CPU
        # and SSD writes on a 16k+ catalogue). The time-based flush interval scales
        # with the measured cost so a multi-hour Store pass keeps flush overhead < ~7 %.
        self.flush_cost = 0.0

    MIN_INTERVAL = 12.0
    MAX_INTERVAL = 180.0
    COST_FACTOR = 15.0

    def flush_interval(self):
        return max(self.MIN_INTERVAL, min(self.MAX_INTERVAL, float(self.flush_cost or 0.0) * self.COST_FACTOR))

    def flush_size(self):
        cost = float(self.flush_cost or 0.0)
        return 400 if cost < 1.0 else max(400, min(5000, int(400 * cost)))

    def mark(self, catalog_id):
        with self.mu:
            if catalog_id not in self.updated:
                self.updated.add(catalog_id)
                self.job['updated_ids'].append(catalog_id)

    def bump(self, key, amount=1):
        with self.mu:
            self.job[key] = int(self.job.get(key) or 0) + amount
            if key == 'done':
                base = int(self.job.get('resume_offset') or 0)
                total = int(self.job.get('overall_total') or self.job.get('total') or 0)
                self.job['overall_done'] = min(total, base + int(self.job.get('done') or 0)) if total else base + int(self.job.get('done') or 0)

    def remember(self, catalog_id, patch):
        with self.mu:
            cur = self.pending.setdefault(catalog_id, {})
            if patch.get('store_appid'):
                cur['store_appid'] = patch['store_appid']
            if patch.get('sgdb_game_id') not in (None, ''):
                cur['sgdb_game_id'] = patch['sgdb_game_id']
            if isinstance(patch.get('metadata'), dict):
                cur['metadata'] = patch['metadata']
            if isinstance(patch.get('artwork'), dict):
                art = dict(cur.get('artwork') or {})
                art.update(patch['artwork'])
                cur['artwork'] = art
            if isinstance(patch.get('matched_title'), dict):
                cur['matched_title'] = patch['matched_title']

    def remember_scan(self, entry, *, matched, sgdb, ext_mode):
        with self.mu:
            self.scanned[str(entry.get('id'))] = {
                't': int(time.time()),
                'fp': self.app._scan_fingerprint(entry),
                'm': bool(matched),
                'sgdb': bool(sgdb),
                'ext': ext_mode,
            }

    def flush(self):
        def stopping():
            stop=getattr(self.app,'_maintenance_stop',None)
            return bool(stop and stop.is_set())
        with self.flush_mu:
            with self.mu:
                batch, self.pending = self.pending, {}
                if stopping():
                    self.scanned.clear();self.last_flush=time.monotonic();return
                seen = dict(self.scanned)
                self.scanned.clear()
                self.last_flush = time.monotonic()
            if seen and not stopping():
                mem = self.app._load_scan_memory()
                mem.update(seen)
                if len(mem) > 200000:
                    mem = dict(sorted(mem.items(), key=lambda kv: kv[1].get('t', 0))[-200000:])
                if not stopping():self.app._save_scan_memory(mem)
            if batch and not stopping():
                started = time.monotonic()
                merged = self.app.catalog.apply_metadata_batch(batch)
                self.flush_cost = max(0.0, time.monotonic() - started)
                for cid in merged.get('canonical_ids') or []:
                    self.mark(cid)
            if stopping():return
            try:
                self.app.store_metadata.save_search_cache()
            except Exception:
                pass
            if stopping():return
            try:
                self.app.external_meta.save()
            except Exception:
                pass
            try:
                self.app._persist_catalog_jobs()
            except Exception:
                pass

    def maybe_flush(self):
        with self.mu:
            due = len(self.pending) >= self.flush_size() or (self.pending and time.monotonic() - self.last_flush >= self.flush_interval())
        if due:
            self.flush()
