import hashlib
import json
import os
import posixpath
import shutil
import tempfile
import time
import zipfile
import secrets
from pathlib import Path
from .save_sync_shared import MAX_FILES, MAX_BYTES, KEEP, runtime_limit
from .redaction import redact_text
from .i18n import tr


class SaveSyncRestoreMixin:
    @staticmethod
    def _apply_mtimes(sidecar, work, single_file):
        """Put back the exact modification times recorded at backup time."""
        try:
            from .user_context import active
            from .user_io import safe_read_text
            mtimes = json.loads(safe_read_text(sidecar,ctx=active(),max_bytes=16*1024*1024,encoding='utf-8'))
        except (OSError, ValueError, PermissionError):
            return
        if not isinstance(mtimes, dict):
            return
        base = Path(work).resolve()
        for rel, ns in mtimes.items():
            if not isinstance(rel, str) or not isinstance(ns, int) or isinstance(ns, bool) or ns <= 0:
                continue
            target = (base / rel)
            try:
                if not target.resolve().is_relative_to(base) or target.is_symlink() or not target.is_file():
                    continue
                os.utime(target, ns=(ns, ns), follow_symlinks=False)
            except (OSError, ValueError):
                continue

    def restore(self, catalog_id, snapshot_id):
        with self._lock:
            return self._restore(catalog_id, snapshot_id)

    def _restore(self, catalog_id, snapshot_id):
        save, err = self._save_path(catalog_id)
        if err:
            return {'ok': False, 'error': err}
        dest_err=self.destination_error()
        if dest_err:return {'ok':False,'error':dest_err,'offline':True}
        if not self._storage_available(save):
            return {'ok':False,'error':tr(f'Volume contenant les sauvegardes du jeu indisponible : {save}', f'Volume holding the game saves unavailable: {save}'),'offline':True}
        sid = Path(str(snapshot_id or '')).name
        z = self._dest(catalog_id) / f'{sid}.zip'
        meta_p = z.with_suffix('.json')
        if not sid or not z.is_file() or not meta_p.is_file():
            return {'ok': False, 'error': tr('Sauvegarde introuvable', 'Save backup not found')}
        if self.user is not None:
            err = self.user.file_error(z) or self.user.file_error(meta_p)
            if err:
                return {'ok': False, 'error': tr(f'Sauvegarde refusée : {err}', f'Save backup refused: {err}')}
        try:
            from .user_context import active
            from .user_io import safe_read_text
            meta = json.loads(safe_read_text(meta_p,ctx=active(),max_bytes=1024*1024,encoding='utf-8'))
        except (OSError, ValueError, PermissionError) as e:
            return {'ok': False, 'error': f'Manifeste de sauvegarde illisible : {redact_text(e)}'}
        if not isinstance(meta, dict) or not isinstance(meta.get('single_file'), bool):
            return {'ok': False, 'error': tr('Manifeste de sauvegarde invalide', 'Invalid backup manifest')}
        safety = None
        parent = save.parent
        try:
            if self.user:self.user.ensure_dir(parent)
            else:parent.mkdir(parents=True, exist_ok=True)
            self._recover_interrupted_restore(save)
            work = Path(tempfile.mkdtemp(prefix='.gd-restore-', dir=parent))
        except OSError as e:
            return {'ok': False, 'error': tr(f'Préparation de la restauration impossible : {redact_text(e)}', f'Cannot prepare the restore: {redact_text(e)}')}
        try:
            # Extract (and validate) first: the safety snapshot below may prune the
            # oldest archive — which can be the very one being restored.
            max_files = runtime_limit('MAX_FILES', MAX_FILES)
            max_bytes = runtime_limit('MAX_BYTES', MAX_BYTES)
            from .user_io import safe_open_read_binary
            archive_fh=safe_open_read_binary(z,ctx=active())
            with archive_fh, zipfile.ZipFile(archive_fh) as zf:
                infos = zf.infolist()
                if len(infos) > max_files:
                    raise RuntimeError(tr(f'Archive refusée : plus de {max_files} entrées', f'Archive refused: more than {max_files} entries'))
                unpacked = 0; seen=set()
                for info in infos:
                    name = info.filename.replace('\\', '/');bare=name[:-1] if name.endswith('/') else name;norm=posixpath.normpath(bare);fold=norm.casefold()
                    if not bare or norm!=bare or fold in seen:raise RuntimeError(tr(f'Entrée ambiguë ou dupliquée dans la sauvegarde : {name}', f'Ambiguous or duplicated entry in the backup: {name}'))
                    seen.add(fold)
                    mode = (int(info.external_attr or 0) >> 16) & 0o170000
                    if name.startswith('/') or '..' in name.split('/') or (mode and mode not in {0o100000, 0o040000}):
                        raise RuntimeError(tr(f'Entrée refusée dans la sauvegarde : {name}', f'Entry refused in the backup: {name}'))
                    if info.flag_bits & 0x1:
                        raise RuntimeError(tr(f'Archive chiffrée non prise en charge : {name}', f'Encrypted archive not supported: {name}'))
                    if not info.is_dir():
                        unpacked += int(info.file_size or 0)
                        if unpacked > max_bytes:
                            raise RuntimeError(tr(f'Archive refusée : plus de {max_bytes // 1024 ** 2} Mo décompressés', f'Archive refused: more than {max_bytes // 1024 ** 2} Mo unpacked'))
                zf.extractall(work)
            sidecar = z.with_suffix('.mtimes')
            if self.user is None or not sidecar.exists() or not self.user.file_error(sidecar):
                self._apply_mtimes(sidecar, work, bool(meta.get('single_file') is True))
            # Like Steam: keep what is on disk now before overwriting it.
            if save.exists():
                safety = self._backup(catalog_id, reason='avant restauration', force=False, preserve_ids={sid})
                if not safety.get('ok'):
                    raise RuntimeError(tr('Sauvegarde de sécurité impossible : ', 'Safety backup impossible: ') + str(safety.get('error')))
            if meta.get('single_file') is True:
                names = [p for p in work.iterdir() if p.is_file()]
                if len(names) != 1:
                    raise RuntimeError(tr('Sauvegarde de fichier unique invalide', 'Invalid single-file backup'))
                new = names[0]
            else:
                new = work
            if not self._storage_available(save):
                return {'ok':False,'error':tr(f'Volume contenant les sauvegardes du jeu indisponible : {save}', f'Volume holding the game saves unavailable: {save}'),'offline':True}
            old = parent / f'.{save.name}.gd-old-{time.time_ns()}-{secrets.token_hex(3)}'
            if save.exists():
                os.replace(save, old)
            try:
                os.replace(new, save)
                if self.user: self.user.own(save, recursive=save.is_dir())
            except BaseException:
                if old.exists():
                    os.replace(old, save)
                raise
            if old.exists():
                shutil.rmtree(old, ignore_errors=True) if old.is_dir() else old.unlink(missing_ok=True)
        except Exception as e:
            return {'ok': False, 'error': redact_text(e)}
        finally:
            shutil.rmtree(work, ignore_errors=True)
        self._log('info', f'saves {catalog_id}: restauré {sid}')
        return {'ok': True, 'restored': sid, 'safety_backup': (safety or {}).get('id')}
