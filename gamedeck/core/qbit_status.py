"""Fast fail-safe qBittorrent status projection for the controller UI."""
import shutil
from .qbit_shared import SERVICE, STATIC_BUILDS
from .secure_fetch import tls_status
from .redaction import redact_text
from .i18n import tr

class QbitStatusMixin:
    def status(self, probe_running=True):
        arch = self._arch_key()
        build = STATIC_BUILDS.get(arch) or {}
        try:
            q = self._managed_cfg()
            managed = bool(q.get('managed'))
            url = q.get('url') or ''
            running = self._answers(url) if (probe_running and url) else False
            service = ''
            if probe_running and managed and self.unit.exists():
                r = self._systemctl('is-active', SERVICE, timeout=5)
                service = (r.stdout or '').strip() if r else ''
            binary = self.binary()
            installed = managed and bool(binary) and self.conf.exists()
            repair_required = bool(managed and not installed)
            repair_reason = ''
            if repair_required:
                missing=[]
                if not binary: missing.append(tr('programme du téléchargeur', 'downloader program'))
                if not self.conf.exists(): missing.append(tr('profil/configuration', 'profile/configuration'))
                repair_reason=tr('Manquant : ', 'Missing: ')+', '.join(missing) if missing else tr('Installation gérée incomplète', 'Managed install incomplete')
            return {
                'ok': True, 'managed': managed, 'installed': installed,
                'repair_required': repair_required, 'repair_reason': repair_reason,
                'running': running, 'url': url, 'binary': str(binary or ''),
                'binary_source': 'gamedeck' if self.managed_bin.is_file() else ('system' if shutil.which('qbittorrent-nox') else ''),
                'version': q.get('managed_version', ''),
                'verified_by': q.get('managed_verified_by', '') or self.job_state().get('verified_by', ''),
                'managed_sha256': q.get('managed_sha256', ''),
                'service': service or ('process' if managed and self.pidfile.exists() else ''),
                'system_binary': shutil.which('qbittorrent-nox') or '',
                'static_available': bool(build), 'static_version': build.get('version', ''),
                'static_release': build.get('release_tag', ''), 'static_repo': build.get('repo', ''),
                'static_sha256': build.get('sha256', ''),
                'verification_policy': 'pinned SHA-256; rebuild fallback = exact GitHub release asset digest + binary version',
                'download_size': build.get('size', 0), 'job': self.job_state(),
                'tls': tls_status(), 'arch': arch,
            }
        except Exception as e:
            return {
                'ok': False, 'error': redact_text(e), 'managed': False, 'installed': False,
                'repair_required': False, 'running': False, 'url': '', 'binary': '',
                'binary_source': '', 'version': '', 'service': '',
                'system_binary': shutil.which('qbittorrent-nox') or '',
                'static_available': bool(build), 'static_version': build.get('version',''),
                'static_release': build.get('release_tag',''), 'static_repo': build.get('repo',''),
                'static_sha256': build.get('sha256',''), 'download_size': build.get('size',0),
                'job': self.job_state(), 'tls': tls_status(), 'arch': arch,
            }
