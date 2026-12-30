"""YAD Simple Installer (YSI) extraction/install lane (stateless mixin over TorrentPipeline)."""
import os
import shutil
import stat
import subprocess
import threading
import time
from pathlib import Path
from .safety import is_within
from .torrent_shared import _slim
from .ysi_native import extract as native_extract, native_plan, native_plan_status
from .torrent_launcher import preferred_native_wrapper
from .redaction import redact_text
from .ysi_script_runner import run_ysi_script
from .torrent_install_trace import TorrentInstallTraceMixin
from .extraction_telemetry import ExtractionTelemetry
from .torrent_ysi_paths import ysi_work_root, ysi_extracted_dir, ysi_payload_name, cleanup_ysi_work, ysi_update_layout_error
from .torrent_ysi_place import TorrentYsiPlaceMixin
from .torrent_ysi_resume import mark_extracted, resumable_extraction; from .torrent_payload_state import cleanup_duplicate_payloads
from .torrent_qbit_cleanup import cleanup_after_commit
from .i18n import tr
# Compatibility contract: script runner parses numeric=info.get('progress_protocol')=='pv-numeric'.
class TorrentYsiMixin(TorrentYsiPlaceMixin, TorrentInstallTraceMixin):
    def _ysi_worker(self, jid, selected, info, work_base, final, library_root=None):
        proc = None
        from .install_scope import memory_verdict, scoped_calls;start, _run, scopes = scoped_calls(self.user, jid)   # YSI in its own unit too
        try:
            j = self.get(jid, False)
            if not j or j.get('status') == 'cancelled':
                return
            work_base = Path(work_base)
            final = Path(final) if final else None
            extract_span=80.0 if j.get('update_mode') else 97.0
            resumed = resumable_extraction(work_base, selected, info)
            if resumed is not None:
                self._trace_install(jid, 'ysi-extract-resume', 'Extraction YSI déjà terminée réutilisée', temp_dir=work_base, extracted_to=resumed)
                return self._ysi_finish(jid, j, info, resumed, final, library_root, work_base, extract_span)
            if work_base.exists():
                shutil.rmtree(work_base, ignore_errors=True)
                cleanup_ysi_work(work_base)
            self._ensure_dir(work_base)
            self._trace_install(jid, 'ysi-extract-plan', 'Préparation de l’extraction YSI', installer=selected, temp_dir=work_base, library_root=library_root or '', final_dir=final or '', engine='ysi-script')
            need = int(info.get('installed_size') or 0)
            try:
                free = shutil.disk_usage((final.parent if final else Path(library_root))).free
            except OSError:
                free = 0
            reserve = 512 * 1024 * 1024
            required = need + reserve if need else 0
            if required and free and free < required:
                raise RuntimeError(tr(f'Espace insuffisant : ~{required/1024/1024/1024:.1f} Go requis, {free/1024/1024/1024:.1f} Go libres', f'Not enough space: ~{required/1024/1024/1024:.1f} GB needed, {free/1024/1024/1024:.1f} GB free'))
            # Plain `pv -s` stays silent when Decky captures stderr through a pipe.  For
            # inspectable LinuxRuleZ payloads, extract the same tar.zst ourselves so
            # progress is measured from bytes instead of terminal output.
            plan,plan_reason=native_plan_status(selected,info); rate=ExtractionTelemetry(info.get('archive_size'),j.get('install_started_at'))
            self._trace_install(jid,'ysi-engine-plan','Sélection du moteur YSI',engine=('tar+zstd' if plan else 'ysi-script'),reason=plan_reason,protocol=info.get('progress_protocol') or 'unknown',archive_bytes=info.get('archive_size') or 0)
            if plan:
                started=float(j.get('install_started_at') or time.time()); last_emit={'at':0.0,'pct':-1.0}
                self._trace_install(jid,'ysi-extract-engine','Extraction YSI native avec progression exacte',installer=selected,temp_dir=work_base,engine='tar+zstd',archive_bytes=plan.get('length') or 0)
                def native_progress(raw_pct):
                    now=time.time(); raw=max(0.0,min(100.0,float(raw_pct or 0)))
                    if raw-last_emit['pct']<0.5 and now-last_emit['at']<0.75:return
                    last_emit.update(at=now,pct=raw); shown=raw*extract_span/100.0
                    self._patch(jid,status='installing',install_stage='extract',install_stage_progress=raw,install_progress=max(0.0,min(extract_span,shown)),install_message=tr('Extraction LinuxRuleZ en cours', 'LinuxRuleZ extraction under way'),install_elapsed=int(now-started),install_progress_indeterminate=False,install_progress_source='native-bytes',**rate.sample(raw,now))
                def register_native(p):
                    with self._install_lock:self._install_processes[jid]=p
                native_extract(selected,plan,work_base,popen=start,on_progress=native_progress,cancelled=lambda:(self.get(jid,False) or {}).get('status')=='cancelled',register=register_native); rc=0
            else:
                def register_script(p):
                    nonlocal proc; proc=p
                    with self._install_lock:self._install_processes[jid]=p
                def script_update(raw,source,message,eta,elapsed):
                    # Empty waiting heartbeats must preserve the last good ETA/speed.
                    patch=dict(status='installing',install_stage='extract',install_message=tr('Extraction LinuxRuleZ en cours', 'LinuxRuleZ extraction under way'),install_elapsed=elapsed,install_progress_source=source)
                    if raw is not None:patch.update(install_progress_indeterminate=False,install_stage_progress=raw,install_progress=max(0.0,min(extract_span,raw*extract_span/100.0)),**rate.stable_sample(raw,fallback_eta=eta))
                    elif eta:patch['install_eta']=eta
                    self._patch(jid,**patch)
                rc=run_ysi_script(selected,work_base,info,home=self.home,popen=start,register=register_script,update=script_update,trace=lambda stage,message,**data:self._trace_install(jid,stage,message,**data),started_at=j.get('install_started_at'))
                current = self.get(jid, False) or {}
                if current.get('status') == 'cancelled':
                    shutil.rmtree(work_base, ignore_errors=True);cleanup_ysi_work(work_base)
                    return
                if rc != 0:self._ysi_native_fallback(jid,j,selected,info,work_base,rc,extract_span=extract_span,rate=rate,popen=start)
            expected = ysi_extracted_dir(work_base, info)
            if expected is None and rc == 0 and native_plan(selected, info):
                # Exit 0 but nothing extracted (a broken pipe inside the script): same fallback.
                self._ysi_native_fallback(jid, j, selected, info, work_base, rc, extract_span=extract_span, rate=rate, popen=start)
                expected = ysi_extracted_dir(work_base, info)
            if not expected or not expected.is_dir():
                raise RuntimeError(tr('YSI terminé mais dossier de jeu extrait introuvable', 'YSI finished but the extracted game folder cannot be found'))
            self._trace_install(jid, 'ysi-extract-done', 'Charge utile YSI extraite', extracted_to=expected, temp_dir=work_base, installer_created_dir=expected)
            try:mark_extracted(work_base, selected, info, expected)
            except OSError as exc:self._log('warning', f'YSI {jid}: marqueur de reprise non écrit : {redact_text(exc)}')
            return self._ysi_finish(jid, j, info, expected, final, library_root, work_base, extract_span)
        except Exception as e:
            from .install_memory import ysi_memory_stopped as stopped
            if not stopped(self, jid, scopes, work_base, lambda: (shutil.rmtree(work_base, ignore_errors=True), cleanup_ysi_work(work_base))):
                self._ysi_failed(jid, e, selected, info, work_base, final, library_root)
        finally:
            memory_verdict(scopes)
            with self._install_lock:
                self._install_processes.pop(jid, None); self._install_threads.pop(jid, None)
    def _ysi_failed(self, jid, e, selected, info, work_base, final, library_root):
        # Keep a verified extraction (marker still present: nothing was moved yet) so the
        # next attempt resumes at placement instead of extracting 100+ GB again.
        kept = resumable_extraction(work_base, selected, info) is not None
        current=self.get(jid, False) or {}
        if current.get('status') != 'cancelled':
            error = redact_text(e) + (tr(' · extraction conservée : relancer l’installation pour reprendre sans réextraire (Annuler libère l’espace)', ' · extraction kept: start the installation again to resume without extracting again (Cancel frees the space)') if kept else '')
            self._trace_install(jid, 'install-error', 'Échec de l’installation YSI', error=str(e), temp_dir=work_base, final_dir=final or '', library_root=library_root or '', extraction_kept=kept)
            self._patch(jid, status='ready', error=error, install_message=tr('Échec installation', 'Install failed'), install_progress=0)
            self._log('error', f'YSI install {jid}: {redact_text(e)}')
        if kept and current.get('status') != 'cancelled':
            return
        try:
            shutil.rmtree(work_base, ignore_errors=True);cleanup_ysi_work(work_base)
        except Exception:pass
    def _ysi_finish(self, jid, j, info, expected, final, library_root, work_base, extract_span):
        self._patch(jid, installer_created_dir=str(expected), install_progress_indeterminate=False)
        final = self._ysi_place(jid, j, expected, final, library_root, work_base, extract_span)
        shutil.rmtree(work_base, ignore_errors=True)
        cleanup_ysi_work(work_base)
        self._trace_install(jid, 'cleanup', 'Dossier temporaire YSI nettoyé', temp_dir=work_base)
        def cleanup_payload_after_commit():
            latest=self.get(jid,False) or j;cleanup_after_commit(self,latest);cleanup_duplicate_payloads(self,latest)
        launcher_rel = str(info.get('launcher') or 'start').replace('\\','/')
        while launcher_rel.startswith('./'):
            launcher_rel = launcher_rel[2:]
        launcher_rel = launcher_rel.lstrip('/')
        launcher = preferred_native_wrapper(final, launcher_rel)
        if launcher is not None:
            try:
                launcher.chmod(launcher.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
            except OSError:
                pass
            latest=self.get(jid, False) or j
            self._patch(jid, extracted_root=str(final), install_progress=100, install_message=tr('Finalisation', 'Finishing'))
            self._trace_install(jid, 'launcher-detected', 'Lanceur YSI/LinuxRuleZ trouvé', launcher=launcher, install_dir=final, declared_launcher=launcher_rel)
            result = self._register(latest, launcher, 'native', final, '')
            cleanup_payload_after_commit()
            return result
        self._trace_install(jid, 'ysi-wrapper-missing', 'Wrapper YSI/LinuxRuleZ introuvable · analyse de repli', install_dir=final, declared_launcher=launcher_rel)
        a = self.analyzer.analyze(final, {})
        playable = [c for c in a.get('candidates') or [] if c.get('kind') not in {'archive','linux-installer'} and c.get('installable') is not False]
        rec = a.get('recommended')
        if rec and rec in playable and (len(playable) == 1 or rec.get('score',0) >= 80):
            latest=self.get(jid, False) or j
            result = self._register(latest, Path(rec['path']), rec.get('runner') or 'native', final, '')
            cleanup_payload_after_commit()
            return result
        else:
            self._patch(jid, status='needs-selection', extracted_root=str(final), analysis=_slim(a),
                        install_progress=100, install_message=tr('Extraction terminée · choisir l’exécutable', 'Extraction finished · choose the executable'))
    def _ysi_native_fallback(self,jid,j,selected,info,work_base,rc,extract_span=99.0,rate=None,popen=None):
        plan=native_plan(selected,info)
        if not plan:raise RuntimeError(tr(f'YSI a quitté avec le code {rc} (extraction directe impossible : archive zstd ou outils tar/zstd introuvables)', f'YSI exited with code {rc} (direct extraction impossible: zstd archive or tar/zstd tools not found)'))
        self._log('info',f'YSI {jid}: script code {rc}, extraction directe de la charge utile')
        self._trace_install(jid,'ysi-fallback','Repli vers extraction native tar/zstd',installer=selected,temp_dir=work_base,script_exit=rc,engine='tar+zstd')
        shutil.rmtree(work_base,ignore_errors=True);self._ensure_dir(work_base);started=float(j.get('install_started_at') or time.time());rate=rate or ExtractionTelemetry(info.get('archive_size'),started)
        progress=lambda pct:self._patch(jid,status='installing',install_stage='extract',install_stage_progress=max(0.0,min(100.0,float(pct or 0))),install_progress=max(0.0,min(float(extract_span),float(pct or 0)*float(extract_span)/100.0)),install_message=tr('Extraction LinuxRuleZ en cours', 'LinuxRuleZ extraction under way'),install_elapsed=int(time.time()-started),install_progress_indeterminate=False,install_progress_source='native-fallback-bytes',**rate.sample(float(pct or 0)))
        def register(proc):
            with self._install_lock:self._install_processes[jid]=proc
        native_extract(selected,plan,work_base,popen=popen or (self.user.popen if self.user else subprocess.Popen),on_progress=progress,cancelled=lambda:(self.get(jid,False) or {}).get('status')=='cancelled',register=register)
    def _start_ysi_install(self, j, selected, info):
        if not info or not info.get('supports_extract'):
            return {'ok':False,'error':tr('Installateur YSI non pris en charge', 'YSI installer not supported')}
        with self._install_lock:
            t=self._install_threads.get(j['id'])
            if t and t.is_alive():
                return {'ok':True,'installing':True,'job':self.get(j['id'],False)}
        try:
            final = self._update_target(j) if j.get('update_mode') else None
            mismatch=ysi_update_layout_error(self.installer,j,final,info)
            if mismatch:return {'ok':False,'error':mismatch,'code':'linuxrulez-layout-repair-required'}
            work, library_root = ysi_work_root(self.installer, self.root, j, final)
        except (RuntimeError, ValueError) as e:
            return {'ok':False,'error':redact_text(e)}
        # Fail synchronously so space/destination errors stay actionable on the game sheet.
        resume = resumable_extraction(work, selected, info)  # already extracted: no new space needed
        name = ysi_payload_name(info)
        conflict = self._ysi_destination_error(j, Path(library_root) / name) if not final and name and library_root is not None else ''
        if conflict:
            self._patch(j['id'], status='ready', error=conflict, install_message=tr('Dossier de destination refusé', 'Destination folder refused'), install_progress=0, install_stage='prepare')
            self._trace_install(j['id'], 'ysi-destination-preflight', 'Installation YSI refusée avant extraction', destination=Path(library_root) / name, error=conflict)
            return {'ok':False,'error':conflict,'code':'destination-conflict','job':self.get(j['id'],False)}
        need = 0 if resume else int(info.get('installed_size') or 0)
        reserve = 512 * 1024 * 1024
        required = need + reserve if need else 0
        space_root = final.parent if final else Path(library_root or work.parent)
        try:
            free = shutil.disk_usage(space_root).free
        except OSError:
            free = 0
        if required and free and free < required:
            error = tr(f'Espace insuffisant : ~{required/1024**3:.1f} Go requis, {free/1024**3:.1f} Go libres sur le disque d’installation', f'Not enough space: ~{required/1024**3:.1f} GB needed, {free/1024**3:.1f} GB free on the install drive')
            self._patch(j['id'], status='ready', error=error, install_message=tr('Espace disque insuffisant', 'Not enough space on the disk'), install_progress=0,
                        install_stage='prepare', required_bytes=required, free_bytes=free, install_library_root=str(library_root or space_root))
            self._trace_install(j['id'], 'ysi-space-preflight', 'Installation YSI refusée avant extraction', required_bytes=required, free_bytes=free, library_root=library_root or space_root)
            return {'ok':False,'error':error,'code':'insufficient-space','required_bytes':required,'free_bytes':free,'install_root':str(library_root or space_root),'job':self.get(j['id'],False)}
        job=self._patch(
            j['id'], status='installing', error=None, install_kind='ysi',
            install_progress=0, install_progress_indeterminate=True, install_stage='prepare', install_stage_progress=0, install_message=(tr('Reprise : placement des fichiers déjà extraits', 'Resuming: placing the files already extracted') if resume else tr('Préparation de la mise à jour YSI', 'Preparing the YSI update') if j.get('update_mode') else tr('Préparation YAD Simple Installer', 'Preparing YAD Simple Installer')),
            install_started_at=time.time(), install_eta='', install_eta_seconds=0, install_speed=0, install_elapsed=0, install_bytes_done=0, install_bytes_total=0,
            install_name=info.get('name') or j.get('title'),
            install_total=int(info.get('installed_size') or 0),
            install_archive_size=int(info.get('archive_size') or 0),
            installer_format='YAD Simple Installer',
            installer_version=info.get('installer_version') or '',
            install_work_root=str(work), install_library_root=str(library_root or ''), install_destination=str(final or '')
        )
        t=threading.Thread(
            target=self._ysi_worker,
            args=(j['id'], Path(selected), dict(info), work, final, library_root),
            daemon=True, name=f'gamedeck-ysi-{j["id"][:8]}'
        )
        with self._install_lock:
            self._install_threads[j['id']]=t
        t.start()
        return {'ok':True,'installing':True,'installer':info,'job':job}
__all__=['TorrentYsiMixin']
