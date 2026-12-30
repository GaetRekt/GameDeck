"""Candidate selection/extraction/install execution for TorrentPipeline."""
import shutil
import time
from pathlib import Path

from .safety import is_within
from .torrent_shared import _INSTALL_NAMES, _slim
from .ysi import inspect_ysi
from .inno_installer import inspect_inno
from .automatic_install_policy import automatic_installer_supported
from .torrent_inno import TorrentInnoMixin, tracked
from .torrent_install_trace import TorrentInstallTraceMixin, archive_engine_hint;from .i18n import tr
class TorrentCandidateMixin(TorrentInnoMixin, TorrentInstallTraceMixin):
    @staticmethod
    def _archive_password_for(job, archive):
        """Known source policy; the secret is never persisted or logged."""
        job=job or {}; recipe=job.get('recipe') if isinstance(job.get('recipe'),dict) else {}
        provenance=' '.join(str(x or '') for x in (job.get('origin_source'),job.get('source_name'),job.get('catalog_source_id'),job.get('source_id'),job.get('provider'),recipe.get('origin_source'))).casefold()
        onlinefix=any(x in provenance for x in ('online-fix','online fix','onlinefix'))
        ofme=bool(__import__('re').search(r'(?<![a-z0-9])ofme(?![a-z0-9])',Path(str(archive or '')).name.casefold()))
        return 'online-fix.me' if onlinefix or ofme else ''

    def _launch_installer(self, job, selected, runner, compat_tool):
        info = inspect_inno(selected) if runner in {'wine', 'proton', 'umu'} and selected.suffix.lower() == '.exe' else None;aside = tracked(self, job)  # An update's setup runs by itself when it can be installed aside (torrent_inno_update).
        if job['id'] in getattr(self, '_automatic_jobs', set()) and (not automatic_installer_supported(selected, info, not aside) or job.get('inno_wizard_needed')):
            self._patch(job['id'], status='needs-selection', install_message=tr('Intervention requise · installation automatique indisponible pour cet installeur', 'Action needed · automatic installation unavailable for this installer'))
            return {'ok':False, 'needs_selection':True, 'error':tr('Cet installeur nécessite une intervention explicite. Ouvrir les détails pour continuer.', 'This installer needs an explicit action. Open the details to go on.')}
        if info and info['silent_supported'] and aside and not job.get('inno_wizard_needed'):   # A silent setup stopped on its wizard opens it the next time
            from .installer_space import setup_room;setup_room(self, job, selected);return self._start_inno_install(job, selected, runner, compat_tool, info)   # Refused, said and waiting for room before it writes
        gid = self._game_id(job)
        temp = {'id': gid, 'title': job.get('title'), 'executable': str(selected), 'runner': runner,
                'installer_msi': selected.suffix.lower() == '.msi', 'sandbox_installer': runner in {'wine','proton','umu'}}
        if compat_tool:
            temp['compat_tool'] = compat_tool
        from .installer_update_context import update_context
        temp,runner,compat_tool=update_context(self,job,temp,runner,compat_tool)
        launched_at = time.time()
        if runner == 'native':
            self._make_exec(selected)
        launched = self.launcher.launch(temp)
        if not launched.get('ok'):
            return launched
        if runner == 'native':
            patched = self._patch(job['id'], status='installer-launched', installer_candidate=str(selected), installer_runner=runner)
            return {
                'ok': True, 'manual_finalize': True, 'launch': launched,
                'message': tr('Script lancé. Finalisation automatique impossible sans destination déclarée.', 'Script started. Automatic finishing is impossible without a declared destination.'),
                'job': patched,
            }
        prefix = Path(temp['prefix']) if temp.get('prefix') else self.home / 'Games' / 'GameDeck' / 'Prefixes' / gid / (runner if runner in {'umu', 'proton'} else 'wine')
        patched = self._patch(
            job['id'], status='awaiting-finalize', installer_candidate=str(selected),
            installer_runner=runner, compat_tool=compat_tool, prefix=str(prefix),
            installer_launched_at=launched_at,
        )
        return {'ok': True, 'awaiting_finalize': True, 'launch': launched, 'job': patched}

    def _install_candidate(self, job, candidate, runner, compat_tool, depth=0):
        if job['id'] in getattr(self, '_automatic_jobs', set()) and self._automatic_stopping():
            return {'ok':False, 'deferred':True, 'error':tr('Installation différée · arrêt du Catalogue', 'Installation postponed · the Catalog is stopping')}
        kind = candidate['kind']
        selected = Path(candidate['path'])
        if kind in {'windows-installer','linux-installer','linux-installer-gog','linux-installer-unsupported'}:
            from .installer_hint_verification import verify_hint
            verification=verify_hint(job,selected)
            if verification:self._patch(job['id'],installer_hint_verification=verification)
        extracted = job.get('extracted_root')
        installer_script = kind == 'script' and any(x in selected.name.lower() for x in _INSTALL_NAMES)

        if kind == 'archive':
            if depth > 2:
                raise RuntimeError(tr('Archives imbriquées trop profondes', 'Archives nested too deep'))
            target = self._update_target(job)
            final = target or self._final_dir(job)
            work = final.parent / f'.gd-extract-{job["id"]}-{depth}'
            from .extract_leftovers import noted;noted(self, job, final.parent)   # A cancel after a hard cut still finds it
            if work.exists():shutil.rmtree(work)
            self._trace_install(job['id'], 'extract-plan', 'Préparation de la décompression', archive=selected, temp_dir=work, final_dir=final, engine=archive_engine_hint(selected), depth=depth, update=bool(target), keep_payload=bool(self._keep_payload(job)))
            from .torrent_archive_install import extract_candidate;from .install_cancel import laid_by, stop_if_cancelled
            extract_candidate(self,job,selected,work)

            pre = self.analyzer.analyze(work, job.get('recipe'), title=job.get('identity_title') or job.get('title'))
            from .payload_sanity import refuse_empty_payload;refuse_empty_payload(job, work, pre, bool(target), None if depth else selected);pre_candidates = pre.get('candidates') or []
            non_archives = [row for row in pre_candidates if row.get('kind') != 'archive' and row.get('score', 0) > 20];nested = pre.get('recommended')
            if nested and nested.get('kind') == 'windows-installer' and (not target or tracked(self, job)):  # A repack in an archive: see torrent_archive_installer.
                from .torrent_archive_installer import run_unpacked_installer
                done = run_unpacked_installer(self, job, work, nested, runner, compat_tool, depth)
                if done is not None:return done
            from .nested_archive import unless_data; nested = unless_data(self, job, pre, nested, non_archives)  # Not the game's own data archives
            if nested and nested.get('kind') == 'archive' and not non_archives:
                if depth >= 2:
                    shutil.rmtree(work, ignore_errors=True)
                    raise RuntimeError(tr('Archives imbriquées trop profondes', 'Archives nested too deep'))
                try:
                    return self._install_candidate(job, nested, runner, compat_tool, depth + 1)
                finally:
                    shutil.rmtree(work, ignore_errors=True)

            if final.exists() and not self._update_path_allowed(job, final):
                shutil.rmtree(work, ignore_errors=True)
                raise RuntimeError(tr(f'Destination non autorisée : {final}', f'Destination not allowed: {final}'))

            touched = set()
            if target:
                self._ensure_dir(target)
                src_dir, dst_dir = self._overlay_source(work, target)
                self._trace_install(job['id'], 'move-plan', 'Application de l’archive dans le dossier existant', source=src_dir, destination=dst_dir, action='overlay')
                touched = self._apply_update_overlay(job, src_dir, dst_dir, 'archive-update', move_source=True)
                shutil.rmtree(work, ignore_errors=True)
                self._trace_install(job['id'], 'move-done', 'Overlay de l’archive appliqué', source=src_dir, destination=dst_dir, touched=len(touched))
                if is_within(selected, target) and laid_by(self, job, selected, target):
                    selected.unlink(missing_ok=True)
            else:
                placed = self._place_tree(job, work, final)
                stop_if_cancelled(self, job, final if placed == 'swap' else None);from .repair_extras import keep_for_job;keep_for_job(self, job, selected, final)   # The « Fix Repair » archive outlives the download

            if not self._keep_payload(job) and not extracted:
                self._drop_torrent(job, False)
                self._cleanup_staging(job)
                self._trace_install(job['id'], 'cleanup', 'Archive/staging nettoyé après extraction')

            if target:
                existing = self.installer.library.get(job.get('update_target_game_id')) or {}
                old_exe = Path(str(existing.get('executable') or ''))
                old_abs = str(old_exe.absolute()) if str(old_exe) else ''
                analysis = self.analyzer.analyze(target, job.get('recipe'), title=job.get('identity_title') or job.get('title'))
                candidates = analysis.get('candidates') or []
                changed = [row for row in candidates if str(Path(row.get('path') or '').absolute()) in touched]
                installable = [row for row in changed if row.get('kind') != 'archive' and row.get('score', 0) > 20 and row.get('installable') is not False]  # A redistributable the update replaced is not the game.

                if existing and old_exe.is_file() and is_within(old_exe, target) and old_abs in touched:
                    job = self._patch(job['id'], extracted_root=str(target), extracting=False, analysis=_slim(analysis)) or job
                    return self._register(job, old_exe, existing.get('runner') or runner, target, existing.get('compat_tool') or compat_tool)

                if installable:
                    recommended = installable[0]
                    decisive = bool(recommended.get('recipe_match') or len(installable) == 1 or recommended.get('score', 0) >= 80)
                    if decisive:
                        job = self._patch(job['id'], extracted_root=str(target), extracting=False, analysis=_slim(analysis)) or job
                        if recommended.get('kind') in {'windows-installer', 'linux-installer'} or (
                            recommended.get('kind') == 'script' and any(x in str(recommended.get('name') or '').lower() for x in _INSTALL_NAMES)
                        ):
                            return self._install_candidate(job, recommended, runner, compat_tool, depth + 1)
                        chosen_runner = recommended.get('runner') or runner
                        return self._register(
                            job, Path(recommended['path']), chosen_runner, target,
                            existing.get('compat_tool') or compat_tool,
                        )

                if existing and old_exe.is_file() and is_within(old_exe, target) and not installable:
                    job = self._patch(job['id'], extracted_root=str(target), extracting=False, analysis=_slim(analysis)) or job
                    return self._register(job, old_exe, existing.get('runner') or runner, target, existing.get('compat_tool') or compat_tool)

                job = self._patch(job['id'], analysis=_slim(analysis), status='needs-selection', extracted_root=str(target), extracting=False, install_progress=100, install_message=tr('Extraction terminée · sélection requise', 'Extraction finished · choice needed'))
                return {'ok': True, 'needs_selection': True, 'extracted': True, 'analysis': analysis, 'job': job}

            analysis = self.analyzer.analyze(final, job.get('recipe'), title=job.get('identity_title') or job.get('title'))
            self._trace_install(job['id'], 'scan-launcher', 'Analyse du dossier extrait pour trouver le lanceur', install_dir=final, candidates=len(analysis.get('candidates') or []), recommended=(analysis.get('recommended') or {}).get('path') or '')
            from .payload_sanity import launch_choices, twins_only, native_beside_windows;from .launcher_doubt import held_message, doubted_lead, settled;playable = launch_choices(analysis);recommended = analysis.get('recommended')
            alone = bool(recommended and recommended['kind'] != 'archive' and not analysis.get('server_only') and not doubted_lead(recommended, analysis) and (recommended.get('recipe_match') or len(playable) == 1 or self.analyzer.confident(analysis) or twins_only(recommended, playable) or native_beside_windows(recommended, analysis, self.analyzer.confident)))
            job = self._patch(job['id'], analysis=_slim(analysis), status='installing' if alone else 'needs-selection', extracted_root=str(final), extracting=False, install_progress=100, install_message=tr('Extraction terminée · lanceur trouvé', 'Extraction finished · launcher found') if alone else (held_message(recommended, analysis) or (tr('Extraction terminée · serveur dédié seulement, pas le jeu', 'Extraction finished · dedicated server only, not the game') if analysis.get('server_only') else tr('Extraction terminée · sélection requise', 'Extraction finished · choice needed'))))  # « sélection requise » is no longer shown for the instant before a game that needs no choice.
            if alone:
                return settled(self, job['id'], self._install_candidate(job, recommended, runner, compat_tool, depth + 1))
            return {'ok': True, 'needs_selection': True, 'extracted': True, 'analysis': analysis, 'job': job}

        if kind == 'linux-installer-gog':
            from .torrent_gog import install_gog
            return install_gog(self,job,selected)
        if kind == 'linux-installer':
            info = candidate.get('installer') or inspect_ysi(selected)
            return self._start_ysi_install(job, selected, info)

        if kind == 'windows-installer' or installer_script:
            chosen_runner = runner if runner in {'wine', 'proton', 'umu'} else (candidate.get('runner') or 'proton') if kind == 'windows-installer' else 'native'
            return self._launch_installer(job, selected, chosen_runner, compat_tool)

        if kind in {'portable', 'native-executable', 'windows-executable', 'script'}:
            if extracted:
                install_dir, executable = Path(extracted), selected
            else:
                source = self._payload_root(job);inside = selected.relative_to(source) if source.is_dir() else Path(selected.name)  # Read before the move — after it, the folder is gone and only the name was kept
                install_dir = self._materialize_payload(job, source)
                executable = install_dir / inside
            if kind == 'windows-executable' and runner == 'native':
                runner = 'proton'
            if kind != 'windows-executable' and runner in {'wine', 'proton', 'umu'}:
                runner = 'native'
            self._make_exec(executable)
            return self._register(job, executable, runner, install_dir, compat_tool if runner in {'proton', 'umu'} else '')
        return {'ok': False, 'error': tr('Installeur Linux GOG/MojoSetup détecté : installation suivie non encore prise en charge. Fichier conservé, aucun jeu enregistré ; choisir une autre version en attendant.', 'Linux GOG/MojoSetup installer found: a tracked installation is not supported yet. File kept, no game registered; choose another version meanwhile.') if kind == 'linux-installer-unsupported' else f'Unsupported candidate type: {kind}'}
