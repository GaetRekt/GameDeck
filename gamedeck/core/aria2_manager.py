"""Root-free aria2c manager for GameDeck."""
import hashlib
import os
import platform
import re
import shutil
import subprocess
import tarfile
import tempfile
import threading
from pathlib import Path

from .secure_fetch import download_https, tls_status
from .operation_lock import OperationLock
from .redaction import redact_text
from .i18n import tr

STATIC_BUILDS = {
    'x86_64': {
        'version': '1.37.0',
        'repo': 'dmesg00/aria2-static-builds',
        'release_tag': 'v1.37.0',
        'url': 'https://github.com/dmesg00/aria2-static-builds/releases/download/v1.37.0/aria2-1.37.0-linux-gnu-64bit-build1.tar.bz2',
        'sha256': '80c0a04aabaedf1f3cf8ec77861547823b7ecc317fb61220b06c28edf97bb964',
        'size': 4320132,
    },
}
MAX_ARCHIVE = 32 * 1024 * 1024

class Aria2Manager:
    def __init__(self, home, logs=None, user_context=None):
        self.home = Path(home)
        self.logs = logs
        self.user = user_context
        self.base = self.home / '.local/share/gamedeck/aria2'
        self.managed_bin = self.base / 'aria2c'
        self._lock = threading.Lock()
        self._job = {'phase': 'idle', 'progress': 0, 'error': ''}

    def _log(self, level, msg):
        if self.logs:
            self.logs.add(level, f'aria2c géré : {msg}')

    def _set_job(self, **patch):
        with self._lock:
            self._job.update(patch)

    def _replace_job(self, value):
        with self._lock:
            self._job = dict(value)

    def job_state(self):
        with self._lock:
            return dict(self._job)

    _VERSION_CACHE = {}

    @classmethod
    def _version(cls, binary):
        """Cached: status() is polled by the UI and this spawns a subprocess."""
        try:
            st = os.stat(binary)
            key = (str(binary), st.st_mtime_ns, st.st_size)
        except OSError:
            return ''
        if key not in cls._VERSION_CACHE:
            cls._VERSION_CACHE[key] = cls._probe_version(binary)
        return cls._VERSION_CACHE[key]

    @staticmethod
    def _probe_version(binary):
        try:
            # Managed binaries live in user-writable folders: never execute them as root.
            from .user_context import run_user
            out = run_user([str(binary), '--version'], capture_output=True, text=True, timeout=3).stdout
        except (OSError, subprocess.TimeoutExpired):
            return ''
        m = re.search(r'aria2 version\s+(\d+\.\d+(?:\.\d+)?)', out or '', re.I)
        return m.group(1) if m else ''

    def system_binary(self):
        return shutil.which('aria2c')

    def binary(self):
        sysbin = self.system_binary()
        if sysbin:
            return sysbin
        if self.managed_bin.is_file() and not self.managed_bin.is_symlink() and os.access(self.managed_bin, os.X_OK):
            if not self.user or not self.user.file_error(self.managed_bin):
                return str(self.managed_bin)
        return None

    def status(self):
        arch = platform.machine().lower()
        build = STATIC_BUILDS.get(arch)
        sysbin = self.system_binary()
        managed = self.managed_bin.is_file() and not self.managed_bin.is_symlink() and os.access(self.managed_bin, os.X_OK) and (not self.user or not self.user.file_error(self.managed_bin))
        chosen = sysbin or (str(self.managed_bin) if managed else '')
        return {
            'ok': True,
            'available': bool(chosen),
            'binary': chosen,
            'source': 'system' if sysbin else ('managed' if managed else ''),
            'version': self._version(chosen) if chosen else '',
            'system_binary': sysbin or '',
            'managed_binary': str(self.managed_bin) if managed else '',
            'static_available': bool(build),
            'static_version': build.get('version') if build else '',
            'static_repo': build.get('repo') if build else '',
            'static_size': build.get('size') if build else 0,
            'job': self.job_state(),
            'tls': tls_status(),
        }

    def _worker(self):
        arch = platform.machine().lower()
        build = STATIC_BUILDS.get(arch)
        tmp = None
        outtmp = None
        try:
            if not build:
                raise RuntimeError(tr(f'Pas de build aria2c géré pour {arch}. Le moteur HTTP intégré reste disponible.', f'No managed aria2c build for {arch}. The built-in HTTP engine remains available.'))
            if self.user:self.user.ensure_dir(self.base,0o700)
            else:
                self.base.mkdir(parents=True,exist_ok=True);os.chmod(self.base,0o700)
            # Verification temporaries live outside the user-owned destination tree.
            # A user must not be able to swap a temp path while privileged code writes it.
            fd, tmpname = tempfile.mkstemp(prefix='gamedeck-aria2-', suffix='.tar.bz2')
            os.close(fd); tmp = Path(tmpname)
            self._replace_job({'phase': 'download', 'progress': 0, 'error': ''})
            def prog(done, total):
                if total:
                    self._set_job(progress=min(95, int(done * 95 / total)))
            meta = download_https(
                build['url'], tmp,
                headers={'User-Agent': 'GameDeck/2.2'},
                timeout=60, max_bytes=MAX_ARCHIVE, progress=prog
            )
            self._set_job(phase='verify', progress=96, backend=meta.get('backend', ''))
            h = hashlib.sha256(tmp.read_bytes()).hexdigest()
            if h.lower() != build['sha256'].lower():
                raise RuntimeError(tr('aria2c téléchargé ne correspond pas à la version attendue : archive refusée', 'The downloaded aria2c is not the expected version: archive refused'))
            fd, outname = tempfile.mkstemp(prefix='gamedeck-aria2-bin-')
            os.close(fd); outtmp = Path(outname)
            with tarfile.open(tmp, 'r:bz2') as tf:
                members = [m for m in tf.getmembers() if m.isfile() and Path(m.name).name == 'aria2c']
                if len(members) != 1:
                    raise RuntimeError(tr('Archive aria2c inattendue', 'Unexpected aria2c archive'))
                m = members[0]
                if m.size <= 0 or m.size > 64 * 1024 * 1024:
                    raise RuntimeError(tr('Binaire aria2c de taille invalide', 'aria2c binary of invalid size'))
                src = tf.extractfile(m)
                if not src:
                    raise RuntimeError(tr('aria2c absent de l’archive', 'aria2c missing from the archive'))
                with open(outtmp, 'wb') as dst:
                    shutil.copyfileobj(src, dst)
            os.chmod(outtmp, 0o700)
            if self.user:self.user.copy_file(outtmp,self.managed_bin,0o755)
            else:
                os.replace(outtmp,self.managed_bin);outtmp=None;os.chmod(self.managed_bin,0o755)
            actual = self._version(self.managed_bin)
            if actual != build['version']:
                self.managed_bin.unlink(missing_ok=True)
                raise RuntimeError(tr(f'Version aria2c inattendue ({actual or "inconnue"})', f'Unexpected aria2c version ({actual or "unknown"})'))
            self._replace_job({'phase': 'done', 'progress': 100, 'error': '', 'backend': meta.get('backend', '')})
            self._log('info', f'installé {actual} via {meta.get("backend","https")}')
        except Exception as e:
            self._replace_job({'phase': 'error', 'progress': 0, 'error': redact_text(e)})
            self._log('error', redact_text(e))
        finally:
            for p in (tmp,outtmp):
                if p:
                    try:p.unlink(missing_ok=True)
                    except OSError:pass

    def install(self):
        sysbin = self.system_binary()
        if sysbin:
            return {'ok': True, 'already': True, 'source': 'system', 'binary': sysbin, 'version': self._version(sysbin)}
        with self._lock:
            if self._job.get('phase') in ('starting', 'download', 'verify'):
                return {'ok': False, 'error': tr('Installation aria2c déjà en cours', 'aria2c install already under way')}
            self._job = {'phase': 'starting', 'progress': 0, 'error': ''}
        if self.user:self.user.ensure_dir(self.base,0o700)
        else:self.base.mkdir(parents=True,exist_ok=True)
        try:lease=OperationLock.try_acquire(self.base/'.install.lock',metadata='aria2c')
        except Exception as exc:
            clean=redact_text(exc)
            self._replace_job({'phase':'error','progress':0,'error':clean})
            return {'ok':False,'error':clean}
        if lease is None:
            self._replace_job({'phase':'busy','progress':0,'error':''})
            return {'ok':False,'error':tr('Installation aria2c déjà en cours dans une autre instance du Catalogue', 'aria2c install already under way in another Catalog instance'),'busy':True}
        def run():
            try:self._worker()
            finally:lease.release()
        threading.Thread(target=run, daemon=True, name='gamedeck-aria2-install').start()
        return {'ok': True, 'started': True}

    def uninstall(self):
        if self.user:self.user.ensure_dir(self.base,0o700)
        else:self.base.mkdir(parents=True,exist_ok=True)
        try:lease=OperationLock.try_acquire(self.base/'.install.lock',metadata='aria2c-uninstall')
        except Exception as exc:return {'ok':False,'error':redact_text(exc)}
        if lease is None:return {'ok':False,'error':tr('Installation aria2c déjà en cours', 'aria2c install already under way'),'busy':True}
        try:
            if not self.managed_bin.exists():return {'ok': True, 'already': True}
            self.managed_bin.unlink();self._replace_job({'phase': 'idle', 'progress': 0, 'error': ''});self._log('info', 'désinstallé')
            return {'ok': True}
        except OSError as e:return {'ok': False, 'error': redact_text(e)}
        finally:lease.release()
