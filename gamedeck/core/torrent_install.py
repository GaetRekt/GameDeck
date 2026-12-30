"""Install orchestration façade for :class:`TorrentPipeline`."""
from .torrent_candidate import TorrentCandidateMixin
from .torrent_materialize import TorrentMaterializeMixin
from .torrent_ysi import TorrentYsiMixin
from .torrent_finalize import TorrentFinalizeMixin
from .redaction import redact_text;from .i18n import tr;from .install_memory import memory_answer;from .install_room_wait import forget_room, room_answer;from .update_outcome import automatic_start, automatic_end;from .adopted_update import note_launched


class TorrentInstallMixin(TorrentCandidateMixin, TorrentMaterializeMixin, TorrentFinalizeMixin, TorrentYsiMixin):
    def install(self, jid, candidate='', runner='auto', compat_tool='', *, automatic=False):
        if not self._job_lock(jid):
            return {'ok': False, 'error': tr('Une opération est déjà en cours sur ce téléchargement', 'An operation is already under way on this download')}
        automatic_start(self, jid, automatic); result = None   # decided here, carried to an apply made later (update_outcome)
        try:result = self._install_steps(jid, candidate, runner, compat_tool); return result
        finally:automatic_end(self, jid, automatic, result); self._job_unlock(jid)

    def _install_steps(self, jid, candidate, runner, compat_tool):
        forget_room(self, jid)
        analyzed = self.analyze(jid)
        if not analyzed.get('ok'):return analyzed
        job, analysis = analyzed['job'], analyzed['analysis'];note_launched(self, job)
        try:
            self._validate_update_identity(job)
        except Exception as exc:
            err=redact_text(exc)
            action='Mise à jour' if job.get('update_mode') else 'Installation'
            self._trace_install(jid, 'identity-blocked', f'{action} refusée avant écriture', error=err, source_title=job.get('title') or '', catalog_id=job.get('catalog_id') or '')
            self._patch(jid, status='ready', error=err, install_message=tr(f'{action} bloquée · source incompatible', ('Update' if job.get('update_mode') else 'Installation')+' blocked · incompatible source'))
            self._log('error', f'update identity blocked {jid}: {err}')
            return {'ok':False,'error':err,'identity_mismatch':True}
        chosen = None
        if candidate:
            chosen = next((row for row in analysis['candidates'] if row.get('relative') == candidate or row.get('path') == candidate), None)
            if not chosen:
                return {
                    'ok': False, 'error': tr('Candidat introuvable dans le contenu analysé', 'Candidate not found in the analysed content'),
                    'needs_selection': True, 'analysis': analysis,
                }
        chosen = chosen or analysis.get('recommended');from .inno_interrupted import finish_tracked_setup;from .launcher_doubt import hold
        if (done := finish_tracked_setup(self, job, chosen, runner)) is not None or (not job.get('update_mode') and (done := hold(self, job, chosen, analysis, candidate)) is not None):return done  # A demo, a splash or a crack's copy is not taken without a word  # a finished tracked setup registers its game (Dead Cells kept 1.4 GB, 27/11; Also when it finished during a restart)
        if not chosen:
            self._patch(jid, status='needs-selection')
            return {'ok': False, 'error': 'No installable candidate detected', 'needs_selection': True, 'analysis': analysis}

        if chosen.get('installable') is False:
            return {'ok': False, 'error': tr('Cet outil auxiliaire n’est pas un lanceur de jeu. Choisir l’installeur ou l’exécutable du jeu.', 'This helper tool is not a game launcher. Choose the installer or the game’s executable.'), 'needs_selection': True, 'analysis': analysis}

        try:
            self._validate_update_identity(job, chosen)
        except Exception as exc:
            err=redact_text(exc)
            action='Mise à jour' if job.get('update_mode') else 'Installation'
            self._trace_install(jid, 'identity-blocked', f'{action} refusée après analyse du payload', error=err, source_title=job.get('title') or '', candidate=chosen.get('path') or chosen.get('relative') or '', catalog_id=job.get('catalog_id') or '')
            self._patch(jid, status='ready', error=err, install_message=tr(f'{action} bloquée · contenu incompatible', ('Update' if job.get('update_mode') else 'Installation')+' blocked · incompatible content'))
            self._log('error', f'update payload identity blocked {jid}: {err}')
            return {'ok':False,'error':err,'identity_mismatch':True}
        self._trace_install(jid, 'candidate-selected', 'Candidat d’installation sélectionné', candidate=chosen.get('path') or chosen.get('relative') or '', kind=chosen.get('kind') or '', runner=chosen.get('runner') or '', score=chosen.get('score') or 0)

        recipe_runner = (job.get('recipe') or {}).get('runner')
        if runner not in {'native', 'wine', 'proton', 'umu'}:
            detected = recipe_runner if recipe_runner in {'native', 'wine', 'proton', 'umu'} else chosen.get('runner') or 'native'
            preferred = str((self.settings.get() if self.settings else {}).get('preferred_runner') or 'auto')
            if str(chosen.get('kind') or '').startswith('windows-') and preferred in {'wine', 'proton', 'umu'}:
                runner = preferred
            else:
                runner = detected
        if runner in {'proton','umu'} and not compat_tool and self.compat:
            preferred_compat = str((self.settings.get() if self.settings else {}).get('preferred_compat') or 'auto')
            tools = self.compat.discover() if preferred_compat != 'auto' else []
            picked = next((row for row in tools if str(row.get('path') or '') == preferred_compat), None)
            default = (picked or self.compat.default()) if runner == 'proton' else picked
            compat_tool = default['path'] if default else ''
        try:
            return self._install_candidate(job, chosen, runner, compat_tool)
        except Exception as exc:
            if jid in getattr(self, '_cancelling', ()) or (self.get(jid, False) or {}).get('status') == 'cancelled':self._patch(jid, extracting=False);return {'ok': False, 'cancelled': True, 'error': tr('Installation annulée', 'Installation cancelled')}  # Stays « Annulé »: not an error, not « ready » again.
            if (answer := memory_answer(self, jid, exc)) is not None:return answer   # Its own unit stopped, Decky untouched
            if (answer := room_answer(self, jid, exc)) is not None:return answer   # Waits for the room, then starts again by itself
            self._trace_install(jid, 'install-error', 'Échec du pipeline d’installation', error=redact_text(exc))
            self._patch(jid, status=getattr(exc, 'job_status', None) or ('needs-selection' if job.get('extracted_root') else 'ready'), error=redact_text(exc), extracting=False, install_message=tr('Installation interrompue', 'Installation interrupted'), install_progress_indeterminate=False)  # No « Décompression en cours » left on a stopped line
            self._log('error', f'torrent install {jid}: {redact_text(exc)}')
            return {'ok': False, 'error': redact_text(exc)}
