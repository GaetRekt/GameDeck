"""Finalization of interactive Wine/Proton/UMU installer jobs."""
import shutil
from pathlib import Path

from .install_cancel import disposable
from .safety import is_within
from .torrent_shared import _SYSTEM_TOP, _WINE_STUB_DIRS, _slim
from .torrent_install_trace import TorrentInstallTraceMixin
from .torrent_qbit_cleanup import cleanup_after_commit
from .i18n import tr


class TorrentFinalizeMixin(TorrentInstallTraceMixin):
    def _prefix_scan(self, j, prefix):
        drive_c = next((p for p in (prefix / 'pfx' / 'drive_c', prefix / 'drive_c') if p.is_dir()), None)
        empty = {'root': str(prefix), 'candidates': [], 'recommended': None, 'recipe': {}, 'truncated': False}
        if not drive_c:
            return None, empty
        since = float(j.get('installer_launched_at') or 0) - 5

        def fresh(p):
            parts = {x.lower() for x in p.relative_to(drive_c).parts[:-1]}
            if parts & _WINE_STUB_DIRS:
                return False
            rel = [x.lower() for x in p.relative_to(drive_c).parts[:-1]]
            # Proton's own Steam stub (steam.exe, Steam.dll, steamclient*) in Program Files*/Steam
            # is the prefix's tooling, never the game — unless a game really lives in steamapps there
            if len(rel) >= 2 and rel[0].startswith('program files') and rel[1] == 'steam' and 'steamapps' not in rel:
                return False
            try:
                return not since or p.stat().st_ctime >= since
            except OSError:
                return False

        rows = []
        truncated = False
        for top in sorted(drive_c.iterdir()):
            if not top.is_dir() or top.is_symlink() or top.name.lower() in _SYSTEM_TOP:
                continue
            analysis = self.analyzer.analyze(top, {}, rel_base=drive_c, extra_filter=fresh)
            truncated = truncated or analysis['truncated']
            rows.extend(c for c in analysis['candidates'] if c['kind'] in {'windows-executable', 'native-executable', 'portable'} and c['score'] > 20)
        rows.sort(key=lambda x: (-x['score'], len(x['relative']), x['relative'].lower()))
        return drive_c, {'root': str(drive_c), 'candidates': rows, 'recommended': rows[0] if rows else None, 'recipe': {}, 'truncated': truncated}

    def finalize(self, jid, candidate='', runner=''):
        if not self._job_lock(jid):
            return {'ok': False, 'error': tr('Une opération est déjà en cours sur ce téléchargement', 'An operation is already under way on this download')}
        try:
            job = self.get(jid, False)
            if not job:
                return {'ok': False, 'error': 'Torrent job not found'}
            from .torrent_inno_resume import completed_inno, finalize_completed
            if completed_inno(job):
                return finalize_completed(self, job, candidate, runner)
            from .inno_interrupted import interrupted_inno, finalize_interrupted
            recovered = interrupted_inno(self, job)   # Never the prefix's tools when the game's own folder is there
            if recovered is not None:
                return finalize_interrupted(self, job, recovered, candidate, runner)
            raw = str(job.get('prefix') or '')
            prefix = Path(raw)
            if not raw or not prefix.exists():
                return {'ok': False, 'error': 'Installer prefix not found'}
            _, analysis = self._prefix_scan(job, prefix)
            exes = analysis['candidates']
            if candidate:
                cand = next((x for x in exes if x['relative'] == candidate or x['path'] == candidate), None)
            else:
                cand = exes[0] if len(exes) == 1 else None
            if not cand:
                patched = self._patch(jid, analysis=_slim(analysis), status='awaiting-finalize')
                return {'ok': True, 'needs_selection': True, 'analysis': analysis, 'job': patched}
            resolved_runner = runner if runner in {'wine', 'proton', 'umu'} else job.get('installer_runner') or cand.get('runner') or 'wine'
            if resolved_runner == 'native':
                resolved_runner = 'proton'
            self._trace_install(jid, 'finalize-selection', 'Lanceur détecté après installateur interactif', launcher=cand.get('path') or '', prefix=prefix, runner=resolved_runner)
            result = self._register(job, Path(cand['path']), resolved_runner, prefix, job.get('compat_tool') or '')
            if result.get('ok') and not self._keep_payload(job):   # Nothing is cleaned for a game that is not registered
                cleanup_after_commit(self,job)
                extracted = job.get('extracted_root')   # An update's is the game's own folder: never removed
                if disposable(self, job, extracted) and not is_within(prefix, extracted, allow_equal=True):
                    shutil.rmtree(extracted, ignore_errors=True)
                    self._trace_install(jid, 'cleanup', 'Ancienne racine extraite nettoyée après finalisation', extracted_root=extracted)
            return result
        finally:
            self._job_unlock(jid)
