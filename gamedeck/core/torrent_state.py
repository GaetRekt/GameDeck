from .steam_session import completion_fields
"""Persistent job-state helpers shared by torrent/direct transfer lanes."""
import threading, time
from pathlib import Path
from .runtime_health import interrupted_words

from .store import JsonStore
from .torrent_shared import TERMINAL_STATES
from .transport_uri import torrent_persistent_identity
from .torrent_direct_state import persistent_direct_parts
from .update_safety import UpdateSafetyManager
from .redaction import redact_text; from .extract_leftovers import sweep_at_start
from .torrent_retention import prune_finished_jobs; from .torrent_payload_state import reconcile_payload_presence; from .torrent_silent import watch as silent_watch; from .transfer_superseded import sweep_all;from .i18n import tr


class TorrentStateMixin:
    def _init_pipeline_state(self, path, home, qbit, installer, library, launcher, compat, settings, logs=None, catalog=None, user_context=None):
        self.store = JsonStore(path, [], records=True)
        self.hold_new_cb = None
        self.on_held_cb = None
        self.home = Path(home)
        self.qbit = qbit
        self.installer = installer
        self.library = library
        self.launcher = launcher
        self.compat = compat
        self.settings = settings
        self.logs = logs
        self.catalog = catalog
        self.user = user_context
        self.root = self.home / 'Games' / 'GameDeck' / 'TorrentStaging'
        if self.user:
            self.user.ensure_dir(self.root)
        else:
            self.root.mkdir(parents=True, exist_ok=True)
        # Imported lazily to avoid a facade/state import cycle while keeping the public
        # PayloadAnalyzer type owned by torrent_pipeline for compatibility.
        from .torrent_pipeline import PayloadAnalyzer
        self.analyzer = PayloadAnalyzer()
        self._busy = set()
        self._automatic_jobs, self._automatic_lock = set(), threading.Lock()
        self._busy_lock = threading.Lock(); self._install_processes = {}
        self._install_threads = {}
        self._install_lock = threading.Lock()
        self._direct_threads = {}
        self._direct_runtime_parts = {}
        self._direct_lock = threading.RLock()
        self._enqueue_lock = threading.RLock()
        self.update_safety = UpdateSafetyManager(Path(path).parent / 'update-safety', logs)
        self.update_history = JsonStore(Path(path).parent / 'update-history.json', [], records=True)
        def recover(rows, cause=interrupted_words(Path(path).parent)):
            rows[:] = [job for job in rows if isinstance(job, dict)]  # A non-object entry aborted backend startup
            for job in rows:
                if job.get('error'):
                    job['error'] = redact_text(job.get('error'))
                if job.get('type') == 'torrent':
                    job['uri'] = torrent_persistent_identity(job.get('uri'))
                if job.get('type') == 'direct' and isinstance(job.get('direct_parts'),list):
                    job['direct_parts'],needs_source=persistent_direct_parts(job['direct_parts'])
                    job['direct_resume_requires_source']=bool(needs_source)
                    if needs_source and job.get('status') in {'queued','downloading'}:
                        job['status']='error';job['state']='error';job['current_download_id']=''
                        job['error']='Lien direct temporaire non persisté — relancer le téléchargement depuis la fiche du jeu.'
                job['auto_install_starting'] = False;from .inno_interrupted import stale_note;job.update(stale_note(job))   # an earlier version’s « had finished » checked again
                interrupted_install = job.get('status') == 'installing'
                interrupted_extract = job['extracting'] = bool(job.get('extracting')) and job.get('status') not in TERMINAL_STATES  # A cancelled or installed job is never brought back as an interrupted unpacking.
                if interrupted_install or interrupted_extract:
                    job['extracting'] = False
                    job['status'] = 'needs-selection' if job.get('extracted_root') else 'ready'
                    job['error'] = tr(f'{cause[0]} · reprendre avec « Continuer l’installation ».', f'{cause[1]} · pick up again with “Continue the install”.')
                    job['install_message'] = tr('Extraction / installation interrompue', 'Extraction / installation interrupted');from .inno_interrupted import restart_note;job.update(restart_note(job) if interrupted_install else {})  # A setup that had finished says so
        self.store.mutate(recover)
        try:
            prune_finished_jobs(self); sweep_all(self)   # Bounded jobs store; Failed lines of a game installed since
        except Exception as exc:
            self._log('warning', f'rétention des transferts : {exc}')
        self._unpack_leftovers = sweep_at_start(self)   # The hidden unpacking folders of lines that will not come back
        for job in self.store.load():
            if job.get('type') == 'direct' and job.get('status') in {'queued', 'downloading'} and not job.get('direct_resume_requires_source'):
                self._start_direct_worker(str(job.get('id') or ''))

    def _log(self, level, msg):
        if self.logs: self.logs.add(level, msg)

    def _ensure_dir(self, path):
        p = Path(path)
        if self.user:
            return self.user.ensure_dir(p)
        p.mkdir(parents=True, exist_ok=True)
        return p

    def list(self, refresh=True):
        rows=self.store.load()
        if refresh:
            try:rows=self.refresh()
            except Exception as exc:self._log('error', f'torrent refresh: {exc}')
        rows=reconcile_payload_presence(self,rows) if refresh else rows
        guard=getattr(self,'quarantine_incompatible_jobs',None);rows=guard(rows) if refresh and callable(guard) else rows;from .install_folder_replace import settle_jobs;rows=settle_jobs(self,rows) if refresh else rows  # A folder moved aside comes back or goes
        return silent_watch(self,rows) if refresh else rows  # a torrent that receives nothing gives way (core/torrent_silent)

    def get(self, jid, refresh=True):
        return next((x for x in self.list(refresh) if x.get('id') == jid), None)

    def clear_finished_jobs(self):
        removed = {'count': 0, 'ids': []}
        def mut(rows):
            gone = [row for row in rows if row.get('status') in TERMINAL_STATES]
            keep = [row for row in rows if row.get('status') not in TERMINAL_STATES]
            removed['count'] = len(rows) - len(keep)
            removed['ids'] = [str(row.get('id') or '') for row in gone if row.get('id')]
            rows[:] = keep
        self.store.mutate(mut)
        drop = getattr(self, 'drop_install_trace', None)
        if callable(drop):
            for jid in removed['ids']:
                drop(jid)
        return removed['count']

    def _save(self, rows):
        self.store.save(rows)

    def _patch(self, jid, **patch):
        if 'error' in patch:patch['error'] = redact_text(patch.get('error'))
        box = {}; from .update_outcome import mark_outcome, said_after
        def fn(rows):
            for row in rows:
                if row.get('id') == jid:
                    if patch.get('status') == 'installed' and row.get('status') != 'installed':patch.update(completion_fields(self.home))
                    row.update(patch)
                    mark_outcome(row, box)   # an update's end is said once (update_outcome)
                    box['job'] = dict(row)
        self.store.mutate(fn)
        return said_after(self, box)

    def _keep_seeding(self):
        return bool(self.settings.get().get('torrent_keep_seeding', False))

    def _keep_payload(self, job):
        return bool((job or {}).get('type') == 'torrent' and self._keep_seeding())

    def _job_lock(self, jid):
        with self._busy_lock:
            if jid in self._busy:
                return False
            self._busy.add(jid)
            return True

    def _job_unlock(self, jid):
        with self._busy_lock:self._busy.discard(jid)
        from .staging_release import settle_quietly; settle_quietly(self, jid)   # A cancel that came while this step worked on the transfer gives its folder back now
