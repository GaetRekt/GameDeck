"""Tracked Inno install lane: explicit ownership, cancellation and actual completion."""
import os
import threading
import time
from pathlib import Path

from .launch_mode_install import registration_candidates
from .inno_components import component_policy, installer_arguments;from .inno_policy_text import policy_message
from .redaction import redact_text
from .safety import safe_id
from .torrent_inno_paths import installed_candidates
from .torrent_inno_update import commit, finish_update, install_places, tracked  # noqa: F401 — `tracked` is read by torrent_candidate
from .torrent_shared import _slim
from .torrent_qbit_cleanup import cleanup_after_commit;from .torrent_language import prepare_selective
from .i18n import tr

class TorrentInnoMixin:
    def _start_inno_install(self, job, selected, runner, compat_tool, info):
        jid = job['id']
        with self._install_lock:
            runs = self.__dict__.setdefault('_inno_runs', {})
            if jid in runs:
                return {'ok': True, 'installing': True, 'job': self.get(jid, False)}
            if job.get('install_kind') == 'inno' and job.get('installer_pid'):
                try:
                    os.kill(int(job['installer_pid']), 0)
                except ProcessLookupError:
                    pass
                else:
                    raise RuntimeError(tr('Ancien processus d’installation à vérifier avant reprise', 'Previous installation process to check before resuming'))
            gid = self._game_id(job)
            final, prefix, work = install_places(self, job, runner)  # An update installs aside: see torrent_inno_update.
            log = self.home / 'Games/GameDeck/Logs' / f'inno-{safe_id(jid)}-{time.time_ns()}.log'
            self._ensure_dir(log.parent)
            run = {'cancel': threading.Event(), 'done': threading.Event(), 'committing': False}
            temp = {'id': gid, 'title': job.get('title'), 'executable': str(selected), 'runner': runner,
                    'prefix': str(prefix), 'install_dir': str(final), 'compat_tool': compat_tool,
                    'sandbox_installer': True, 'installer_job_id': jid, 'foreign_languages': prepare_selective(self, job, selected)}
            policy = component_policy(selected)
            temp['inno_component_policy'] = policy
            patched = self._patch(jid, status='installing', error=None, install_kind='inno',
                                  installer_format=info['format'], installer_version=info['version'],
                                  installer_candidate=str(selected), installer_runner=runner, compat_tool=compat_tool,
                                  prefix=str(prefix), install_work_root=str(work), install_destination=str(job.get('update_target_dir') or final) if job.get('update_mode') else str(final),
                                  install_started_at=time.time(), install_elapsed=0, install_stage='installer',
                                  install_progress=None, install_stage_progress=None, install_progress_indeterminate=True,
                                  install_progress_source='process-lifecycle', install_speed=0, install_eta='', install_eta_seconds=0,
                                  install_message=(policy_message(policy) if policy else tr('Installation Inno silencieuse · progression non fournie par l’installeur', 'Silent Inno installation · no progress given by the installer')), installer_log=str(log),
                                  installer_exit_code=None, install_activity=None, installer_verification=None, installer_component_policy=policy, installer_diagnostic=None)
            thread = threading.Thread(target=self._inno_worker, args=(jid, temp, log, run),
                                      daemon=True, name='gamedeck-inno-' + jid[:8])
            runs[jid] = run
            self._install_threads[jid] = thread
        self._trace_install(jid, 'inno-start', 'Installation Inno suivie', installer=selected,
                            version=info['version'], destination=final, progress='indeterminate')
        try:
            thread.start()
        except Exception:
            with self._install_lock:
                self._install_threads.pop(jid, None)
                runs.pop(jid, None)
                run['done'].set()
            raise
        return {'ok': True, 'installing': True, 'job': patched}
    def _inno_worker(self, jid, temp, log, run):
        try:
            last = [-3]
            from .installer_activity import InstallerActivity;from .installer_stall import stall_fields;from .installer_written import WrittenWatch
            def register(proc):
                with self._install_lock:
                    self._install_processes[jid] = proc
                    run['process'] = proc
                run['activity'] = InstallerActivity(proc.pid)
                run['activity'].sample()
                self._patch(jid, installer_pid=proc.pid)
            def heartbeat(elapsed):
                if elapsed - last[0] >= 3 and not run['cancel'].is_set():
                    last[0] = elapsed
                    probe = run.get('activity')
                    self._patch(jid, install_elapsed=elapsed, **stall_fields(run, probe.sample() if probe else None), **run.setdefault('written', WrittenWatch(temp.get('install_dir'))).fields())
            def verification(done,total):
                if not run['cancel'].is_set():
                    self._patch(jid,install_stage='verify',install_progress=round(done*100/total,2),install_progress_indeterminate=False,
                                install_progress_source='payload-md5',install_message=tr(f'Vérification des fichiers · {done}/{total}', f'Checking files · {done}/{total}'),installer_verification={'kind':'md5','done':done,'total':total})
            from .installer_runtime_prepare import transfer_progress;from .installer_progress_log import job_progress;from .start_menu_links import exe_snapshot
            before = exe_snapshot(temp.get('install_dir') or '')   # The game's folder's programs before the setup (/DIR= puts the game there)
            result = self.launcher.run_installer(temp, installer_arguments(temp, log),
                                                register=register, cancelled=run['cancel'].is_set, heartbeat=heartbeat, verification=verification, preparation=transfer_progress(self,jid,run['cancel'].is_set), progress=job_progress(self,jid,run['cancel'].is_set) if (temp.get('inno_component_policy') or {}).get('private_title_progress') is True else None)
            if run['cancel'].is_set() or result.get('cancelled'):
                return
            self._patch(jid, installer_exit_code=result.get('exit_code'))
            self._trace_install(jid, 'inno-exit', 'Sortie réelle de l’installeur', exit_code=result.get('exit_code'),
                                success=bool(result.get('ok')), timed_out=bool(result.get('timed_out')))
            if result.get('memory_killed'):from .install_memory import memory_stopped;memory_stopped(self, jid, result.get('memory_peak'));return   # Its own unit stopped, Decky untouched; tried again once by itself
            if result.get('timed_out'):   # Stopped for inactivity: its partial folder goes, the line says it plainly
                from .installer_idle import stopped_idle;from .torrent_inno_paths import MARKER
                raise stopped_idle(self, jid, temp, result, MARKER)
            if not result.get('ok'):
                from .inno_diagnostic import failure_message
                raise RuntimeError(failure_message(self,jid,log,result))
            from .inno_ran import refuse_unrun;refuse_unrun(log, temp, self.get(jid, False))   # 0 from a wrapper that never started the setup
            job = self.get(jid, False)
            if not job:return
            self._validate_update_identity(job)
            final = Path(temp['install_dir'])
            analysis = installed_candidates(self, final, job.get('recipe') or {}, title=job.get('identity_title') or job.get('title'), prefix=temp.get('prefix') or '', before=before)
            with self._install_lock:
                if run['cancel'].is_set():
                    return
                run['committing'] = True
            if job.get('update_mode'):
                return finish_update(self, job, temp)
            rows, job, chosen = registration_candidates(self, job, temp, analysis)
            job = self._patch(jid, extracted_root=str(final), analysis=_slim(analysis),
                              install_stage='scan', install_stage_progress=None, install_progress_source='installer-exit', install_progress_indeterminate=False, install_progress=100,
                              install_message=tr('Installeur terminé · vérification du lanceur', 'Installer finished · checking the launcher'))
            if chosen and (len(rows) == 1 or chosen.get('recipe_match') or chosen.get('launch_modes_anchor') or self.analyzer.confident(analysis)):
                commit(self, job, chosen, temp, final, cleanup_after_commit)
            else:
                self._patch(jid, status='needs-selection', install_message=(tr('Installeur terminé · choisir le lanceur', 'Installer finished · choose the launcher') if rows else
                            tr('Installeur terminé sans lanceur de jeu reconnu · voir le journal', 'Installer finished without a recognised game launcher · see the log')))
        except Exception as exc:
            if not run['cancel'].is_set():
                current = self.get(jid, False) or {}
                if current.get('status') != 'installed':
                    self._patch(jid, status='ready', error=redact_text(exc), install_progress_indeterminate=False,
                                install_message=getattr(exc, 'line', '') or tr('Installation interrompue · fichiers conservés', 'Installation interrupted · files kept'))
                self._trace_install(jid, 'inno-error', 'Installation Inno non aboutie', error=redact_text(exc))
        finally:
            with self._install_lock:
                proc = run.get('process')
                if proc is None or proc.poll() is not None:
                    self._install_processes.pop(jid, None)
                    self._inno_runs.pop(jid, None)
                else:
                    self._patch(jid, status='installing', error='Arrêt du processus non confirmé ; nettoyage bloqué')
                self._install_threads.pop(jid, None)
                run['done'].set()

    def _cancel_inno(self, jid):
        with self._install_lock:
            current = self.get(jid, False) or {}
            run = getattr(self, '_inno_runs', {}).get(jid)
            registered = not current.get('update_mode') and any(row.get('id') == self._game_id(current) or
                             (current.get('install_work_root') and row.get('install_dir') == current['install_work_root']) for row in self.library.list())
            if registered or current.get('status') == 'installed' or (run and run['committing']):
                return {'ok': False, 'error': tr('Finalisation en cours ou jeu installé : nettoyage refusé', 'Finishing, or game installed: cleanup refused')}
            if run:
                run['cancel'].set()
        if run:
            self._terminate_install_process(jid)
            if not run['done'].wait(5):
                return {'ok': False, 'error': tr('Arrêt de l’installeur en cours ; aucun fichier supprimé', 'The installer is stopping; no file deleted')}
            if run.get('process') is not None and run['process'].poll() is None:
                return {'ok': False, 'error': tr('Processus encore actif ; aucun fichier supprimé', 'Process still running; no file deleted')}
            with self._install_lock:
                self._inno_runs.pop(jid, None)
                self._install_processes.pop(jid, None)
            self._patch(jid, status='ready', install_progress_indeterminate=False, install_message=tr('Installeur arrêté', 'Installer stopped'))
        elif current.get('installer_pid'):
            # After an unexpected backend restart, never delete a prefix while a
            # possibly surviving child (or a reused PID) exists. No signal by stale PID.
            try:
                os.kill(int(current['installer_pid']), 0)
            except ProcessLookupError:
                pass
            else:
                return {'ok': False, 'error': tr('Processus d’installation à vérifier avant nettoyage', 'Installation process to check before cleanup')}
        return {'ok': True}
