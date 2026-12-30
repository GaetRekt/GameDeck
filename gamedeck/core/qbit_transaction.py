"""Transactional qBittorrent install/reset worker.

The worker owns the destructive switch from an existing endpoint to GameDeck's
private instance and the rollback path. Keeping it separate makes rollback logic
independently testable while QbitManager.install() remains unchanged.
"""
import hashlib
import re
import secrets
import shutil
import threading
from pathlib import Path

from .qbit_shared import STATIC_BUILDS
from .operation_lock import OperationLock
from .redaction import redact_text
from .i18n import tr


class QbitInstallTransactionMixin:
    def _install_worker(self, source):
        # Managed setup/reset is transactional from the user's point of view. In
        # particular, a failed password/port reset must not destroy a previously
        # working managed instance.
        old_q = dict(self._managed_cfg())
        old_managed = bool(old_q.get('managed'))
        old_conf = None
        try:
            if self.conf.is_file() and not self.conf.is_symlink() and (not self.user or not self.user.file_error(self.conf)):
                if self.user:old_conf=self.user.read_bytes(self.conf,max_bytes=16*1024*1024)
                else:
                    from .user_io import safe_read_bytes
                    old_conf=safe_read_bytes(self.conf,max_bytes=16*1024*1024)
        except (OSError,PermissionError,ValueError):
            old_conf = None
        destructive_started = False
        try:
            binary = None
            version = ''
            sysbin = shutil.which('qbittorrent-nox')
            if source in ('auto', 'system') and sysbin:
                binary = Path(sysbin)
                version = self._version(binary)
                self._log('info', f'binaire système {binary} ({version})')
            elif source == 'system':
                raise RuntimeError(tr('qbittorrent-nox non installé sur le système', 'qbittorrent-nox is not installed on the system'))
            else:
                build=STATIC_BUILDS.get(self._arch_key(), {})
                reusable=False
                if self.managed_bin.is_file() and build:
                    h=hashlib.sha256()
                    if self.user:
                        reader=self.user.open_read_binary(self.managed_bin,max_bytes=512*1024*1024)
                    else:
                        from .user_io import safe_open_read_binary
                        reader=safe_open_read_binary(self.managed_bin,max_bytes=512*1024*1024)
                    with reader as fh:
                        for chunk in iter(lambda:fh.read(1024*1024),b''):h.update(chunk)
                    got=h.hexdigest().lower()
                    saved=str(self._managed_cfg().get('managed_sha256') or '').lower()
                    pinned=str(build.get('sha256') or '').lower()
                    reusable=bool(got and (got==pinned or (re.fullmatch(r'[0-9a-f]{64}',saved or '') and got==saved)))
                    if reusable and self._version(self.managed_bin)!=build.get('version'):
                        reusable=False
                if reusable:
                    version=build['version'];self._set(verified_by='stored-sha256',sha256=got)
                else:
                    self._set(phase='download', progress=0)
                    version = self._download_static()
                binary = self.managed_bin
            self._set(phase='configure', progress=99)
            destructive_started = True
            self._stop_unlocked()  # a previous managed instance must not keep the old port/password
            port = self._free_port()
            username = 'gamedeck'
            password = secrets.token_urlsafe(18)
            self._write_profile(port, username, password)
            url = f'http://127.0.0.1:{port}'
            self._set(phase='start')
            mode = self._start_service(binary, version)
            webapi = self._wait_ready(url, username, password)
            # Do not make managed mode a one-way migration: keep an external
            # connection private so uninstall can restore it.
            self._save_external_backup()
            self.settings.update({'qbittorrent': {'url': url, 'username': username, 'password': password}})
            self.settings.store.mutate(lambda d: d.setdefault('qbittorrent', {}).update({'managed': True, 'managed_version': version, 'managed_mode': mode,
                                                                                               'managed_sha256': str(self.job_state().get('sha256') or ''),
                                                                                               'managed_verified_by': str(self.job_state().get('verified_by') or '')}))
            self._set(phase='done', progress=100, error='', webapi=webapi, mode=mode, rolled_back=False)
            self._log('info', f'prêt sur {url} (WebAPI {webapi}, {mode})')
        except Exception as e:
            original = redact_text(e)
            tail=redact_text(self._log_tail())
            if tail and tail not in original:
                original += ' · log qBittorrent: ' + tail[-1400:]
            rollback_error = ''
            rolled_back = False
            if destructive_started:
                try:
                    self._stop_unlocked()
                    if old_managed:
                        # Restore both persistent settings and the exact profile bytes.
                        self.settings.store.mutate(lambda d: d.__setitem__('qbittorrent', dict(old_q)))
                        if old_conf is not None:
                            self._ensure_dir(self.conf.parent, 0o700)
                            self._write_bytes(self.conf, old_conf, 0o600)
                        rr = self._start_unlocked()
                        if not rr.get('ok'):
                            rollback_error = redact_text(rr.get('error') or tr('redémarrage de l’ancienne instance impossible', 'cannot restart the previous instance'))
                        else:
                            rolled_back = True
                    else:
                        # First managed install failed: persisted external settings were
                        # never replaced, so remove only the temporary private profile.
                        if self.profile.exists():
                            shutil.rmtree(self.profile, ignore_errors=True)
                        try:self.external_backup.unlink()
                        except OSError:pass
                        rolled_back = True
                except Exception as rexc:
                    rollback_error = redact_text(rexc)
            detail = original + (f' · rollback: {rollback_error}' if rollback_error else '')
            self._set(phase='error', error=detail, rolled_back=rolled_back, rollback_error=rollback_error)
            self._log('error', detail)

    def install(self, source='auto'):
        if source not in ('auto', 'system', 'static'):
            return {'ok': False, 'error': tr('source invalide', 'invalid source')}
        with self._lock:
            if self._job.get('phase') in ('starting', 'download', 'configure', 'start'):
                return {'ok': False, 'error': tr('Installation déjà en cours', 'Installation already under way')}
            self._job = {'phase': 'starting', 'progress': 0, 'error': ''}
        if self.user:self.user.ensure_dir(self.base,0o700)
        else:self.base.mkdir(parents=True,exist_ok=True)
        try:lease=OperationLock.try_acquire(self.base/'.install.lock',metadata='qbittorrent')
        except Exception as exc:
            clean=redact_text(exc)
            with self._lock:self._job={'phase':'error','progress':0,'error':clean}
            return {'ok':False,'error':clean}
        if lease is None:
            with self._lock:self._job={'phase':'busy','progress':0,'error':''}
            return {'ok':False,'error':tr('Installation qBittorrent déjà en cours dans une autre instance du Catalogue', 'qBittorrent installation already under way in another Catalog instance'),'busy':True}
        def run():
            try:self._install_worker(source)
            finally:lease.release()
        threading.Thread(target=run, daemon=True, name='gamedeck-qbit-install').start()
        return {'ok': True, 'started': True}

