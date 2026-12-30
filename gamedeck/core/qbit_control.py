"""Managed qBittorrent process/service control."""
import os
import shutil
import signal
import time
from .qbit_shared import SERVICE
from .operation_lock import OperationLock
from .redaction import redact_text
from .i18n import tr

class QbitControlMixin:
    def _runtime_lease(self, action):
        try:
            if self.user:self.user.ensure_dir(self.base,0o700)
            else:self.base.mkdir(parents=True,exist_ok=True,mode=0o700)
            return OperationLock.try_acquire(self.base/'.install.lock',metadata=f'qbittorrent-{action}')
        except Exception as exc:
            self._log('error',redact_text(exc));return False

    def ensure_running(self):
        lease=self._runtime_lease('ensure')
        if not lease:return
        try:
            q = self._managed_cfg()
            if not q.get('managed') or q.get('managed_mode') == 'systemd':return
            binary = self.binary()
            if binary and self.conf.exists() and not self._pid_alive() and not self._answers(q.get('url') or ''):
                try:self._spawn(binary, q.get('managed_version', ''))
                except OSError as e:self._log('error', 'redémarrage impossible : '+redact_text(e))
        finally:lease.release()

    def _start_unlocked(self):
        q = self._managed_cfg()
        if not q.get('managed'):
            return {'ok': False, 'error': tr("qBittorrent n'est pas géré par le Catalogue", 'qBittorrent is not managed by the Catalog')}
        binary = self.binary()
        if not binary:
            return {'ok': False, 'error': tr('Binaire qBittorrent introuvable : relancer l’installation', 'qBittorrent binary not found: run the installation again')}
        try:
            if q.get('managed_mode') == 'systemd' and self.unit.exists():
                r = self._systemctl('start', SERVICE)
                if not r or r.returncode != 0:
                    return {'ok': False, 'error': redact_text((r.stderr if r else '') or tr('systemctl a échoué', 'systemctl failed'))}
            elif not self._pid_alive():
                self._spawn(binary, q.get('managed_version', ''))
            self._wait_ready(q['url'], q.get('username', ''), q.get('password', ''), timeout=30)
            return {'ok': True}
        except Exception as e:return {'ok': False, 'error': redact_text(e)}

    def start(self):
        lease=self._runtime_lease('start')
        if not lease:return {'ok':False,'error':tr('Installation/configuration qBittorrent déjà en cours', 'qBittorrent installation/configuration already under way'),'busy':True}
        try:return self._start_unlocked()
        finally:lease.release()

    def _stop_unlocked(self):
        errors=[]
        if self.unit.exists():
            r=self._systemctl('stop', SERVICE)
            if not r or r.returncode!=0:errors.append((getattr(r,'stderr','') if r else '') or tr('systemctl stop a échoué', 'systemctl stop failed'))
        pid = self._pid_alive()
        if pid:
            try:
                if self._pid_is_ours(pid):os.kill(pid, signal.SIGTERM)
                for _ in range(50):
                    time.sleep(0.1)
                    if not self._pid_is_ours(pid):break
                else:
                    if self._pid_is_ours(pid):os.kill(pid, signal.SIGKILL)
            except OSError as exc:errors.append(redact_text(exc))
        try:self.pidfile.unlink()
        except OSError:pass
        return {'ok':not errors,**({'error':redact_text('; '.join(x for x in errors if x))} if errors else {})}

    def stop(self):
        lease=self._runtime_lease('stop')
        if not lease:return {'ok':False,'error':tr('Installation/configuration qBittorrent déjà en cours', 'qBittorrent installation/configuration already under way'),'busy':True}
        try:return self._stop_unlocked()
        finally:lease.release()

    def uninstall(self, purge=False):
        lease=self._runtime_lease('uninstall')
        if not lease:return {'ok':False,'error':tr('Installation/configuration qBittorrent déjà en cours', 'qBittorrent installation/configuration already under way'),'busy':True}
        try:
            stopped=self._stop_unlocked()
            if not stopped.get('ok'):return stopped
            if self.unit.exists():
                disabled=self._systemctl('disable', SERVICE)
                if not disabled or disabled.returncode!=0:
                    return {'ok':False,'error':redact_text((getattr(disabled,'stderr','') if disabled else '') or tr('systemctl disable a échoué', 'systemctl disable failed'))}
                try:self.unit.unlink()
                except OSError as exc:return {'ok':False,'error':tr('Suppression unité qBittorrent impossible : ', 'Cannot delete the qBittorrent unit: ')+redact_text(exc)}
                reloaded=self._systemctl('daemon-reload')
                if not reloaded or reloaded.returncode!=0:
                    return {'ok':False,'error':redact_text((getattr(reloaded,'stderr','') if reloaded else '') or tr('Le système n’a pas pu relire le service de qBittorrent', 'The system could not read qBittorrent’s service again'))}
            try:self.managed_bin.unlink(missing_ok=True)
            except OSError as exc:return {'ok':False,'error':tr('Suppression binaire qBittorrent impossible : ', 'Cannot delete the qBittorrent binary: ')+redact_text(exc)}
            if purge and self.profile.exists():
                try:shutil.rmtree(self.profile)
                except OSError as exc:return {'ok':False,'error':tr('Purge qBittorrent incomplète : ', 'Incomplete qBittorrent purge: ')+redact_text(exc)}
            restored = self._restore_external_backup()
            def clear(d):
                q = d.setdefault('qbittorrent', {})
                was_managed = bool(q.get('managed'))
                for k in ('managed', 'managed_version', 'managed_mode', 'managed_sha256', 'managed_verified_by'):q.pop(k, None)
                if was_managed:q.update(restored or {'url': 'http://127.0.0.1:8080', 'username': '', 'password': ''})
            self.settings.store.mutate(clear)
            with self._lock:self._job = {'phase': 'idle', 'progress': 0, 'error': ''}
            return {'ok': True}
        finally:
            lease.release()
