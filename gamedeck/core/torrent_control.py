"""Pause/resume/cancel/analyze controls for TorrentPipeline jobs."""
import os
import shutil
import signal
import time
from pathlib import Path

from .safety import is_within
from .redaction import redact_text
from .torrent_ysi_paths import cleanup_ysi_work
from .torrent_qbit_cleanup import drop_torrent, cleanup_staging;from .i18n import tr;from .staging_release import cancel_answer, on_cancel


class TorrentControlMixin:
    def _hash(self, jid):
        job = self.get(jid)
        if not job or not job.get('hash'):
            raise RuntimeError(tr('Pause et reprise ne concernent pas un téléchargement direct.', 'Pause and resume do not apply to a direct download.') if (job or {}).get('type') == 'direct' else 'Torrent hash not available yet')
        return job, job['hash']

    def pause(self, jid):
        try:
            _, torrent_hash = self._hash(jid)
            self.qbit.client().pause(torrent_hash)
            return {'ok': True}
        except Exception as exc:
            return {'ok': False, 'error': redact_text(exc)}

    def resume(self, jid):
        try:
            job, torrent_hash = self._hash(jid)
            self._validate_update_identity(job)
            client = self.qbit.client()
            client.resume(torrent_hash)
            try:
                client.reannounce(torrent_hash)
            except Exception as exc:
                self._log('error', f'reannounce {jid}: {redact_text(exc)}')
            self._patch(jid, resume_requested_at=int(time.time()))
            return {'ok': True, 'reannounce': True}
        except Exception as exc:
            return {'ok': False, 'error': redact_text(exc)}

    def quarantine_incompatible_jobs(self, rows=None):
        """Pause persisted cross-game catalogue torrents before they can waste bandwidth/write files."""
        live={'queued','downloading','paused','ready','torrent-error'};blocked=[]
        for job in list(rows if isinstance(rows,list) else self.store.load()):
            if job.get('type')!='torrent' or job.get('status') not in live or not job.get('catalog_id') or not job.get('title'):continue
            # Quarantine is a state transition, not a polling-time error. Once a
            # job is already paused/blocked, do not hit qBittorrent or spam the log on
            # every Downloads/game-sheet refresh.
            if job.get('identity_mismatch') and job.get('status')=='paused' and str(job.get('state') or '')=='identityBlocked':continue
            try:self._validate_update_identity(job)
            except Exception as exc:
                err=redact_text(exc);h=str(job.get('hash') or '')
                if h:
                    try:self.qbit.client().pause(h)
                    except Exception as pause_exc:self._log('warning',f'identity quarantine pause {job.get("id")}: {redact_text(pause_exc)}')
                self._patch(job.get('id'),status='paused',state='identityBlocked',error=err,identity_mismatch=True,install_message=tr('Bloqué · source incompatible', 'Blocked · incompatible source'))
                self._log('error',f'identity quarantine {job.get("id")}: {err}');blocked.append(str(job.get('id') or ''))
        return self.store.load() if blocked else (rows if isinstance(rows,list) else self.store.load())

    def _staging_dir(self, job):
        raw = str(job.get('save_path') or '')
        return Path(raw) if raw and is_within(raw, self.root) else None

    def _drop_torrent(self, job, delete_files=False, local=True):
        try:return drop_torrent(self,job,bool(delete_files),local)
        except Exception as exc:
            self._log('error',f'qBittorrent delete {job.get("id")}: {redact_text(exc)}')
            raise RuntimeError(tr(f'Annulation non confirmée par le téléchargeur : {redact_text(exc)}', f'Cancel not confirmed by the downloader: {redact_text(exc)}')) from exc

    def _cleanup_staging(self, job):
        return cleanup_staging(self,job)

    def _terminate_install_process(self, jid):
        with self._install_lock:
            proc = self._install_processes.get(jid)
        if not proc or proc.poll() is not None:
            return
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except (ProcessLookupError, PermissionError, OSError):
            try:
                proc.terminate()
            except OSError:
                pass
        deadline = time.time() + 3
        while proc.poll() is None and time.time() < deadline:
            time.sleep(.05)
        if proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError, OSError):
                try:
                    proc.kill()
                except OSError:
                    pass

    @staticmethod
    def _terminate_direct_process(proc):
        if not proc or getattr(proc,'returncode',None) is not None:return
        pid=int(getattr(proc,'pid',0) or 0)
        if pid<=0:raise RuntimeError(tr('Processus direct sans PID contrôlable', 'Direct process without a controllable PID'))
        try:os.kill(pid,signal.SIGTERM)
        except ProcessLookupError:return
        except OSError as exc:raise RuntimeError(tr(f'Arrêt téléchargement direct impossible : {redact_text(exc)}', f'Cannot stop the direct download: {redact_text(exc)}')) from exc
        deadline=time.time()+3
        while getattr(proc,'returncode',None) is None and time.time()<deadline:time.sleep(.05)
        if getattr(proc,'returncode',None) is None:
            try:os.kill(pid,signal.SIGKILL)
            except ProcessLookupError:return
            except OSError as exc:raise RuntimeError(tr(f'Kill téléchargement direct impossible : {redact_text(exc)}', f'Cannot kill the direct download: {redact_text(exc)}')) from exc
            deadline=time.time()+2
            while getattr(proc,'returncode',None) is None and time.time()<deadline:time.sleep(.05)
            if getattr(proc,'returncode',None) is None:raise RuntimeError(tr('Le processus direct ne répond pas à SIGKILL', 'The direct process does not answer SIGKILL'))

    def cancel(self, jid, delete_files=False):
        job = self.get(jid, False)
        if not job:
            return {'ok': False, 'error': 'Torrent job not found'}
        if job.get('status') == 'installed':
            from .finished_job import cancel_installed; return cancel_installed(self, job, delete_files)  # Let go once its game is uninstalled
        from .install_cancel import ask_cancel,disposable;cancelling,refused=ask_cancel(self,jid)  # Known to the workers before any process is stopped: see torrent_direct_retry.cancelled.
        if refused:return refused
        try:
            if job.get('install_kind') == 'inno':
                stopped = self._cancel_inno(jid)
                if not stopped.get('ok'):
                    return stopped
                job = self.get(jid, False) or job
            if job.get('type') == 'direct' and job.get('status') in {'queued', 'downloading', 'paused'}:
                download_id = str(job.get('current_download_id') or '')
                if download_id:
                    with self.installer.downloads._process_lock:proc=self.installer.downloads.processes.get(download_id)
                    self._terminate_direct_process(proc)
                    try:self.installer.downloads.patch(download_id,status='cancelled')
                    except Exception as exc:self._log('error',f'download state cancel {download_id}: {redact_text(exc)}')
                self._patch(jid, status='cancelled', state='cancelled', install_message=tr('Annulé', 'Cancelled'), current_download_id='', staging_release=bool(delete_files))
                from .torrent_direct_hold import forget; forget(self, jid); return {'ok': True, 'direct': True, **on_cancel(self, jid, delete_files)}   # Its folder given back once nothing writes there
            self._terminate_install_process(jid)
            detached = self._drop_torrent(job, delete_files, False)   # GameDeck's own removal waits for nothing to write there (staging_release)
            work = job.get('install_work_root');from .extract_leftovers import dropped;dropped(self, job)   # The hidden unpacking folders, also after a hard cut
            if disposable(self, job, work):
                shutil.rmtree(work, ignore_errors=True)
                if job.get('install_kind') == 'ysi':cleanup_ysi_work(work)
            if delete_files:
                extracted = job.get('extracted_root')
                if disposable(self, job, extracted):
                    shutil.rmtree(extracted, ignore_errors=True)
            # A cancelled line says « Annulé » and nothing else: no error left from an earlier state of the job.
            self._patch(jid, status='cancelled', state='cancelled', error='', payload_missing=False, install_message=tr('Annulé', 'Cancelled'), install_progress=job.get('install_progress', 0), extracting=False, staging_release=bool(delete_files), **({'qbit_detached': True} if isinstance(detached, dict) and detached.get('removed') else {}))
            return cancel_answer(self, jid, job, delete_files)   # Its folder given back now or later; a trial cancelled with its files leaves no line
        except Exception as exc:
            return {'ok': False, 'error': redact_text(exc)}
        finally:cancelling.discard(jid)  # Done (the line says « Annulé ») or refused (the transfer goes on, uncancelled).

    def _payload_root(self, job):
        if job.get('extracted_root') and Path(job['extracted_root']).exists():
            return Path(job['extracted_root'])
        content = str(job.get('content_path') or '')
        if content and Path(content).exists():
            return Path(content)
        save = Path(job.get('save_path') or '')
        name = job.get('name') or ''
        candidate = save / name if name else save
        return candidate if candidate.exists() else save

    def analyze(self, jid, refresh=True):
        job = self.get(jid, refresh)
        if not job:
            return {'ok': False, 'error': 'Torrent job not found'}
        if job.get('payload_missing'):return {'ok':False,'error':job.get('error') or tr('Fichiers téléchargés introuvables', 'Downloaded files not found'),'status':'error','job':job}
        if job.get('status') not in {'ready', 'needs-selection', 'awaiting-finalize', 'installer-launched'}:
            from .torrent_analyze_state import not_ready; return not_ready(job)   # Said for the state the transfer is in
        from .torrent_inno_resume import analyze_ready
        return analyze_ready(self, job)
