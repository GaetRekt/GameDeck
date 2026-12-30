"""Durable Steam catalogue population checkpoint owned by the backend.

Steam shortcut creation itself must run in Steam's frontend because Decky exposes
``SteamClient.Apps`` only there.  This coordinator makes the *job* durable: the
frontend leases a tiny batch, performs idempotent shortcut mutations, then commits
that batch.  A frontend crash/reload therefore replays at most one small batch and
continues from the last committed cursor without requiring the Settings page.

The immutable ID snapshot is kept separate from the frequently-written cursor
state.  A 100k-game population therefore fsyncs a tiny state document per batch
instead of rewriting megabytes of IDs twice for every eight games.
"""
from __future__ import annotations

import hashlib
import threading
import time
from pathlib import Path

from .store import JsonStore
from .i18n import tr


class SteamCatalogPopulation:
    SCHEMA = 2
    SNAPSHOT_SCHEMA = 1
    LEASE_TTL = 30
    MAX_IDS = 200_000

    def __init__(self, path, catalog, logs=None):
        self.store = JsonStore(path, {})
        self.snapshot_dir = Path(path).with_name(Path(path).stem + '-snapshots')
        self.catalog = catalog
        self.logs = logs
        self.lock = threading.RLock()
        raw = self.store.load() or {}
        had_inline_ids = isinstance(raw.get('ids'), list) and bool(raw.get('ids'))
        if not had_inline_ids:
            raw = dict(raw)
            raw['ids'] = self._load_snapshot_ids(raw.get('job_id'))
        self.state = self._normalize(raw)
        expected_total = self._as_int(raw.get('total'), 0)
        if expected_total > 0 and not self.state.get('ids') and self.state.get('phase') in {'running', 'cancelled', 'error'}:
            # Never resume a cursor without the exact immutable target list. Starting the
            # action again will create a fresh safe snapshot from the current catalogue.
            self.state.update({'phase': 'error', 'cursor': 0, 'total': 0, 'lease': None,
                               'current': tr('Ajout à Steam interrompu', 'Adding to Steam was interrupted'),
                               'error': tr('Liste des jeux à ajouter perdue · relancer « Ajouter tout le catalogue »', 'The list of games to add was lost · run “Add the whole catalog” again')})
        if had_inline_ids and self.state.get('job_id'):
            # One-time migration: preserve the old snapshot once, then
            # shrink the hot state file before the first lease/commit rewrite.
            self._write_snapshot_locked()
            self._save_locked()
            self._prune_snapshots_locked()
        if self.state.get('phase') == 'done':
            # A crash can occur after the tiny state was committed but before the immutable
            # snapshot unlink. Completed jobs never need their target list again.
            self.state['ids'] = []
            self._drop_snapshot_locked()
        if self.state.get('phase') == 'running':
            # A process/frontend restart invalidates the previous SteamClient lease.
            # Keep the committed cursor and immediately make the next batch claimable.
            self.state['lease'] = None
            self.state['restarts'] = int(self.state.get('restarts') or 0) + 1
            self.state['current'] = tr('Reprise automatique après redémarrage', 'Resumed automatically after a restart')
            self.state['updated_at'] = int(time.time())
            self._save_locked()

    @staticmethod
    def _as_int(value, default=0, low=0, high=None):
        try:
            out = int(value)
        except (TypeError, ValueError, OverflowError):
            out = int(default)
        out = max(int(low), out)
        if high is not None:
            out = min(int(high), out)
        return out

    @staticmethod
    def _eligible(row):
        return ((not row.get('stale') or row.get('installed') or row.get('adopted_shortcut'))
                and (not row.get('identity_unreliable') or row.get('installed') or row.get('adopted_shortcut'))
                and not row.get('steam_native_link'))

    @staticmethod
    def _default():
        return {
            'schema': SteamCatalogPopulation.SCHEMA, 'phase': 'idle', 'job_id': '',
            'ids': [], 'cursor': 0, 'total': 0, 'artwork': True, 'lease': None,
            'synced': 0, 'failed': 0, 'cleaned': 0, 'artwork_deferred': 0,
            'batches': 0, 'restarts': 0, 'resumes': 0, 'current': '', 'error': '',
            'started_at': 0, 'updated_at': 0, 'finished_at': 0,
        }

    def _snapshot_path(self, job_id):
        token = hashlib.sha256(str(job_id or '').encode('utf-8', 'replace')).hexdigest()[:24]
        return self.snapshot_dir / f'{token}.json'

    def _load_snapshot_ids(self, job_id):
        job = str(job_id or '').strip()
        if not job:
            return []
        path = self._snapshot_path(job)
        if not path.is_file():
            return []
        try:
            doc = JsonStore(path, {}).load() or {}
        except Exception:
            return []
        if not isinstance(doc, dict) or str(doc.get('job_id') or '') != job:
            return []
        ids = doc.get('ids') if isinstance(doc.get('ids'), list) else []
        return [str(x)[:256] for x in ids[:self.MAX_IDS] if str(x or '').strip()]

    def _write_snapshot_locked(self):
        job = str(self.state.get('job_id') or '').strip()
        if not job:
            return
        ids = list(self.state.get('ids') or [])[:self.MAX_IDS]
        JsonStore(self._snapshot_path(job), {}).save({
            'schema': self.SNAPSHOT_SCHEMA, 'job_id': job, 'ids': ids,
        })

    def _drop_snapshot_locked(self):
        job = str(self.state.get('job_id') or '').strip()
        if not job:
            return
        try:
            self._snapshot_path(job).unlink(missing_ok=True)
        except OSError:
            pass

    def _prune_snapshots_locked(self):
        current = self._snapshot_path(self.state.get('job_id')) if self.state.get('job_id') else None
        try:
            for path in self.snapshot_dir.glob('*.json'):
                if current is not None and path == current:
                    continue
                try:
                    path.unlink()
                except OSError:
                    pass
        except OSError:
            pass

    def _normalize(self, value):
        out = self._default()
        if isinstance(value, dict):
            out.update(value)
        ids = out.get('ids') if isinstance(out.get('ids'), list) else []
        out['ids'] = [str(x)[:256] for x in ids[:self.MAX_IDS] if str(x or '').strip()]
        stored_total = self._as_int(out.get('total'), 0, 0, self.MAX_IDS)
        out['total'] = len(out['ids']) if out['ids'] else stored_total
        out['cursor'] = self._as_int(out.get('cursor'), 0, 0, out['total'])
        out['schema'] = self.SCHEMA
        out['job_id'] = str(out.get('job_id') or '')[:128]
        out['artwork'] = bool(out.get('artwork', True))
        for key in ('synced', 'failed', 'cleaned', 'artwork_deferred', 'batches', 'restarts', 'resumes'):
            out[key] = self._as_int(out.get(key), 0, 0, self.MAX_IDS * 100)
        for key in ('started_at', 'updated_at', 'finished_at'):
            out[key] = self._as_int(out.get(key), 0, 0)
        out['current'] = str(out.get('current') or '')[:512]
        out['error'] = str(out.get('error') or '')[:1024]
        if out.get('phase') not in {'idle', 'running', 'cancelled', 'done', 'error'}:
            out['phase'] = 'idle'
        lease = out.get('lease')
        if isinstance(lease, dict):
            start = self._as_int(lease.get('start'), out['cursor'], 0, out['total'])
            end = self._as_int(lease.get('end'), start, start, out['total'])
            lease_ids = lease.get('ids') if isinstance(lease.get('ids'), list) else []
            lease_ids = [str(x)[:256] for x in lease_ids[:16] if str(x or '').strip()]
            owner = str(lease.get('owner') or '')[:128]
            lease_id = str(lease.get('id') or '')[:128]
            claimed_at = self._as_int(lease.get('claimed_at'), 0, 0)
            out['lease'] = ({'id': lease_id, 'owner': owner, 'start': start, 'end': end,
                             'ids': lease_ids, 'claimed_at': claimed_at}
                            if owner and lease_id and end > start and lease_ids else None)
        else:
            out['lease'] = None
        return out

    def _save_locked(self):
        persisted = dict(self.state)
        # The immutable list has its own per-job snapshot.  This keeps every hot
        # lease/commit write small while the in-memory state still has O(1) access.
        persisted.pop('ids', None)
        self.store.save(persisted)

    def _public_locked(self):
        s = dict(self.state)
        s.pop('ids', None)
        lease = s.pop('lease', None) or {}
        s['leased'] = bool(lease)
        claimed_at = self._as_int(lease.get('claimed_at'), 0, 0)
        s['lease_age'] = max(0, int(time.time()) - claimed_at) if lease else 0
        s['done'] = self._as_int(s.get('cursor'), 0, 0, self._as_int(s.get('total'), 0, 0, self.MAX_IDS))
        total = self._as_int(s.get('total'), 0, 0, self.MAX_IDS)
        s['progress'] = (100.0 * s['done'] / total) if total else (100.0 if s.get('phase') == 'done' else 0.0)
        s['active'] = s.get('phase') == 'running'
        return s

    def status(self):
        with self.lock:
            return {'ok': True, **self._public_locked()}

    def _snapshot_ids(self):
        fast = getattr(self.catalog, 'steam_population_ids', None)
        if callable(fast):
            try:
                return [str(x) for x in fast(self.MAX_IDS) if str(x or '').strip()][:self.MAX_IDS]
            except (AttributeError, TypeError):
                pass
        rows = self.catalog.steam_projection()
        ids = [str(row.get('id')) for row in rows if row.get('id') and self._eligible(row)]
        return ids[:self.MAX_IDS]

    @staticmethod
    def legacy_fingerprint(ids):
        """An older localStorage fingerprint (weak; detection only)."""
        return f"{len(ids)}:{ids[0] if ids else ''}:{ids[-1] if ids else ''}"

    @staticmethod
    def fingerprint(ids):
        """Strong ordered snapshot identity for cursor imports created+."""
        digest = hashlib.sha256()
        for value in ids:
            raw = str(value or '').encode('utf-8', 'replace')
            digest.update(len(raw).to_bytes(4, 'big'))
            digest.update(raw)
        return f"v2:{len(ids)}:{digest.hexdigest()[:32]}"

    def start(self, artwork=True, resume_hint=None):
        with self.lock:
            # A cancelled/error job is intentionally resumable from the durable cursor.
            if self.state.get('phase') in {'running', 'cancelled', 'error'} and self.state.get('ids') and int(self.state.get('cursor') or 0) < int(self.state.get('total') or 0):
                if self.state.get('phase') != 'running':
                    self.state['phase'] = 'running'
                    self.state['resumes'] = int(self.state.get('resumes') or 0) + 1
                    self.state['current'] = tr('Reprise de l’ajout à Steam', 'Resuming adding games to Steam')
                    self.state['error'] = ''
                    self.state['lease'] = None
                    self.state['artwork'] = bool(artwork)
                    self.state['updated_at'] = int(time.time())
                    self._save_locked()
                return {'ok': True, 'started': False, 'resumed': True, 'job': self._public_locked()}
        ids = self._snapshot_ids(); hint = resume_hint if isinstance(resume_hint, dict) else {}
        imported_cursor = 0; legacy_replayed = False
        fingerprint = str(hint.get('fingerprint') or '')
        if fingerprint and fingerprint == self.fingerprint(ids):
            imported_cursor = self._as_int(hint.get('cursor'), 0, 0, len(ids))
        elif fingerprint and fingerprint == self.legacy_fingerprint(ids):
            # The legacy total:first:last token can collide when middle rows changed.
            # Replaying from zero is idempotent and guarantees we never skip a game.
            legacy_replayed = True
        now = int(time.time())
        job_id = hashlib.sha1(f"steam-population:{time.time_ns()}:{len(ids)}".encode()).hexdigest()[:12]
        with self.lock:
            self.state = self._default()
            self.state.update({'phase': 'running' if imported_cursor < len(ids) else 'done', 'job_id': job_id, 'ids': ids,
                               'cursor': imported_cursor, 'total': len(ids), 'artwork': bool(artwork),
                               'resumes': 1 if imported_cursor else 0, 'legacy_migrated': bool(imported_cursor),
                               'legacy_replayed': legacy_replayed,
                               'current': (tr('Reprise là où l’ajout s’était arrêté', 'Resuming where the adding stopped') if imported_cursor else
                                           tr('Reprise de l’ajout depuis le début', 'Adding again from the start') if legacy_replayed else
                                           tr('En attente de Steam', 'Waiting for Steam')) if ids else tr('Aucun jeu à ajouter', 'No game to add'),
                               'started_at': now, 'updated_at': now, 'finished_at': now if imported_cursor >= len(ids) else 0})
            # Snapshot first, state second: a crash cannot make a committed state point at
            # an ID list that was never durably written. Per-job names preserve the old job.
            self._write_snapshot_locked()
            self._save_locked()
            self._prune_snapshots_locked()
            if self.state.get('phase') == 'done':
                self.state['ids'] = []
                self._drop_snapshot_locked()
            return {'ok': True, 'started': bool(ids), 'resumed': False, 'job': self._public_locked()}

    def cancel(self):
        with self.lock:
            if self.state.get('phase') != 'running':
                return {'ok': True, 'already': True, 'job': self._public_locked()}
            self.state.update({'phase': 'cancelled', 'current': tr('Ajout à Steam interrompu', 'Adding to Steam stopped'), 'lease': None,
                               'updated_at': int(time.time())})
            self._save_locked()
            return {'ok': True, 'job': self._public_locked()}

    def release(self, client_id):
        client = str(client_id or '')[:128]
        with self.lock:
            lease = self.state.get('lease') or {}
            if client and lease.get('owner') == client:
                self.state['lease'] = None
                self.state['updated_at'] = int(time.time())
                self._save_locked()
                return {'ok': True, 'released': True}
            return {'ok': True, 'released': False}

    def claim(self, client_id, limit=8):
        client = str(client_id or '').strip()[:128]
        if not client:
            return {'ok': False, 'error': tr('Agent Steam sans identifiant', 'Steam agent without an identifier')}
        limit = self._as_int(limit, 8, 1, 16)
        now = int(time.time())
        with self.lock:
            if self.state.get('phase') != 'running':
                return {'ok': True, 'rows': [], 'job': self._public_locked()}
            cursor = self._as_int(self.state.get('cursor'), 0, 0, self._as_int(self.state.get('total'), 0, 0, self.MAX_IDS))
            total = self._as_int(self.state.get('total'), 0, 0, self.MAX_IDS)
            if cursor >= total:
                self.state.update({'phase': 'done', 'current': tr('Ajout à Steam terminé', 'Adding to Steam finished'), 'lease': None,
                                   'finished_at': now, 'updated_at': now})
                self._save_locked()
                self.state['ids'] = []
                self._drop_snapshot_locked()
                return {'ok': True, 'rows': [], 'job': self._public_locked()}
            lease = self.state.get('lease') or {}
            if lease:
                age = max(0, now - self._as_int(lease.get('claimed_at'), 0, 0))
                if lease.get('owner') != client and age < self.LEASE_TTL:
                    return {'ok': True, 'busy': True, 'rows': [], 'retry_after': max(1, self.LEASE_TTL-age), 'job': self._public_locked()}
                if lease.get('owner') == client and age < self.LEASE_TTL:
                    ids = list(lease.get('ids') or [])
                    return {'ok': True, 'lease_id': lease.get('id'), 'ids': ids, 'job': self._public_locked()}
            end = min(total, cursor + limit)
            all_ids = self.state.get('ids') or []
            ids = list(all_ids[cursor:end])  # Copy only this tiny batch, never the whole 100k list
            if not ids:
                self.state.update({'phase': 'error', 'lease': None, 'current': tr('Liste des jeux à ajouter incohérente', 'The list of games to add is inconsistent'),
                                   'error': tr('La liste ne contient pas les jeux suivants', 'The list does not hold the next games'), 'updated_at': now})
                self._save_locked()
                return {'ok': False, 'error': self.state['error'], 'rows': [], 'job': self._public_locked()}
            lease_id = hashlib.sha1(f"{self.state.get('job_id')}:{cursor}:{end}:{time.time_ns()}".encode()).hexdigest()[:16]
            self.state['lease'] = {'id': lease_id, 'owner': client, 'start': cursor, 'end': end,
                                   'ids': ids, 'claimed_at': now}
            self.state['current'] = tr(f'Ajout à Steam {cursor}/{total}', f'Adding to Steam {cursor}/{total}')
            self.state['updated_at'] = now
            self._save_locked()
            return {'ok': True, 'lease_id': lease_id, 'ids': ids, 'job': self._public_locked()}

    def commit(self, client_id, lease_id, stats=None):
        client = str(client_id or '')[:128]; lease_id = str(lease_id or '')[:128]
        stats = stats if isinstance(stats, dict) else {}
        now = int(time.time())
        with self.lock:
            lease = self.state.get('lease') or {}
            if self.state.get('phase') != 'running':
                return {'ok': False, 'stale': True, 'error': tr('Ajout à Steam inactif', 'Adding to Steam is not running'), 'job': self._public_locked()}
            if not lease or lease.get('id') != lease_id or lease.get('owner') != client:
                return {'ok': False, 'stale': True, 'error': tr('Lot Steam expiré ou repris par un autre agent', 'Steam batch out of date or taken over by another agent'), 'job': self._public_locked()}
            total = self._as_int(self.state.get('total'), 0, 0, self.MAX_IDS)
            end = self._as_int(lease.get('end'), self.state.get('cursor') or 0, 0, total)
            self.state['cursor'] = end
            for key in ('synced', 'failed', 'cleaned', 'artwork_deferred'):
                inc = self._as_int(stats.get(key), 0, 0, self.MAX_IDS * 10)
                self.state[key] = self._as_int(self.state.get(key), 0, 0, self.MAX_IDS * 100) + inc
            self.state['batches'] = self._as_int(self.state.get('batches'), 0, 0, self.MAX_IDS * 100) + 1
            self.state['lease'] = None
            cursor = int(self.state.get('cursor') or 0)
            if cursor >= total:
                self.state.update({'phase': 'done', 'current': tr('Ajout à Steam terminé', 'Adding to Steam finished'), 'finished_at': now})
            else:
                self.state['current'] = tr(f'Ajout à Steam {cursor}/{total}', f'Adding to Steam {cursor}/{total}')
            self.state['updated_at'] = now
            self._save_locked()
            if self.state.get('phase') == 'done':
                self.state['ids'] = []
                self._drop_snapshot_locked()
            return {'ok': True, 'job': self._public_locked()}
