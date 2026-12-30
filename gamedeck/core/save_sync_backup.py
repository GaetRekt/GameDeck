import hashlib
import json
import os
import re
import shutil
import tempfile
import time
import zipfile
import secrets
from pathlib import Path
from .save_sync_shared import MAX_FILES, MAX_BYTES, KEEP, runtime_limit
from .redaction import redact_text
from .i18n import tr
AUTOMATIC_REASONS = frozenset({'fin de session', 'avant partie', 'après partie'})   # made by GameDeck itself; the others rotate apart


class SaveSyncBackupMixin:
    def delete(self, catalog_id, snapshot_id):
        """Remove one copy and its manifest. The game's own saves are never touched; nothing else in the folder either."""
        sid = str(snapshot_id or '')
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,119}', sid):
            return {'ok': False, 'error': tr('Sauvegarde introuvable', 'Save backup not found')}
        with self._lock:
            dest_err = self.destination_error()
            if dest_err:
                return {'ok': False, 'error': dest_err, 'offline': True}
            z = self._dest(catalog_id) / f'{sid}.zip'
            if z.is_symlink() or not z.is_file():
                return {'ok': False, 'error': tr('Sauvegarde introuvable', 'Save backup not found')}
            err = self.user.file_error(z) if self.user is not None else ''
            if err:
                return {'ok': False, 'error': tr(f'Sauvegarde refusée : {err}', f'Save backup refused: {err}')}
            try:
                freed = z.stat().st_size
                z.unlink()
                for ext in ('.json', '.mtimes'):  # Its manifest and its timestamps: nothing of a removed copy stays behind.
                    z.with_suffix(ext).unlink(missing_ok=True)
            except OSError as e:
                return {'ok': False, 'error': tr(f'Suppression impossible : {redact_text(e)}', f'Cannot delete: {redact_text(e)}')}
            self._log('info', f'saves: une copie supprimée pour {catalog_id}')
            return {'ok': True, 'freed': freed}

    def backup(self, catalog_id, reason='manuel', force=False):
        with self._lock:
            return self._backup(catalog_id, reason=reason, force=force)

    def _backup(self, catalog_id, reason='manuel', force=False, preserve_ids=None):
        save, err = self._save_path(catalog_id)
        if err:
            return {'ok': False, 'error': err}
        if not self._storage_available(save):
            return {'ok':False,'error':tr(f'Volume contenant les sauvegardes du jeu indisponible : {save}', f'Volume holding the game saves unavailable: {save}'),'offline':True}
        self._recover_interrupted_restore(save)
        if not save.exists():
            return {'ok': False, 'error': tr(f'Dossier des sauvegardes introuvable : {save}', f'Saves folder not found: {save}')}
        try:
            files, base = self._walk(save)
        except (OSError, RuntimeError) as e:
            return {'ok': False, 'error': redact_text(e)}
        total = sum(f[1] for f in files)
        max_bytes = runtime_limit('MAX_BYTES', MAX_BYTES)
        if total > max_bytes:
            return {'ok': False, 'error': tr(f'Sauvegardes trop volumineuses ({total // 1024 ** 2} Mo) : dossier mal défini ?', f'Saves too large ({total // 1024 ** 2} Mo): wrong folder?')}
        fp = self._fingerprint(files)
        existing = self.list(catalog_id)
        same = next((b for b in existing if b.get('fingerprint') == fp), None)
        if same and not force:
            return {'ok': True, 'unchanged': True, 'id': same['id']}
        d = self._dest(catalog_id)
        dest_err=self.destination_error()
        if dest_err:return {'ok':False,'error':dest_err,'offline':True}
        try:
            if self.user:self.user.ensure_dir(d)
            else:d.mkdir(parents=True, exist_ok=True)
        except (OSError,PermissionError) as e:
            return {'ok': False, 'error': tr(f'Dossier de sauvegarde inaccessible : {redact_text(e)}', f'Backup folder unreachable: {redact_text(e)}')}
        created_ns = time.time_ns()
        created_s = created_ns // 1_000_000_000
        sid = time.strftime('%Y%m%d-%H%M%S', time.localtime(created_s)) + f'-{(created_ns // 1_000_000) % 1000:03d}-{created_ns % 1_000_000:06d}-{secrets.token_hex(8)}'
        final_zip = d / f'{sid}.zip'
        if self.user:
            fd, tmp_name = tempfile.mkstemp(prefix='gamedeck-save-', suffix='.zip')
            os.close(fd); tmp = Path(tmp_name)
        else:
            tmp = d / f'.{sid}.zip.tmp'
        try:
            with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as z:
                for rel, _, _ in files:
                    src = (base / rel) if save.is_dir() else save
                    z.write(src, rel)
            if self.user:
                self.user.copy_file(tmp, final_zip, 0o600)
            else:
                os.replace(tmp, final_zip); tmp = None
        except Exception as e:
            return {'ok': False, 'error': tr(f'Écriture de la sauvegarde impossible : {redact_text(e)}', f'Cannot write the save backup: {redact_text(e)}')}
        finally:
            if tmp is not None:
                try: tmp.unlink(missing_ok=True)
                except OSError: pass
        newest_ns = max((f[2] for f in files), default=0)
        meta = {'created_at': int(created_s), 'created_at_ns': int(created_ns), 'reason': str(reason)[:40], 'files': len(files), 'bytes_raw': total,
                'fingerprint': fp, 'fingerprint_version': 2,
                'newest_mtime': newest_ns // 1_000_000_000, 'newest_mtime_ns': newest_ns, 'single_file': save.is_file(),
                'host': os.uname().nodename if hasattr(os, 'uname') else ''}
        # zipfile cannot restore modification times; keep them exactly (ns) in a sidecar
        # read only on restore, so a restored save is recognised as that snapshot.
        final_side = d / f'{sid}.mtimes'
        side_tmp = d / f'.{sid}.mtimes.tmp'
        try:
            payload = json.dumps({rel: mt for rel, _, mt in files})
            if self.user:
                self.user.write_text(final_side, payload, 0o600)
            else:
                self._safe_write_text(final_side, payload, 0o600)
        except OSError:
            # Optional: restore still works, only exact post-restore fingerprint matching is lost.
            try: side_tmp.unlink(missing_ok=True)
            except OSError: pass
            try: final_side.unlink(missing_ok=True)
            except OSError: pass
        final_meta = d / f'{sid}.json'
        meta_tmp = d / f'.{sid}.json.tmp'
        try:
            payload = json.dumps(meta, ensure_ascii=False)
            if self.user:
                self.user.write_text(final_meta, payload, 0o600)
            else:
                self._safe_write_text(final_meta, payload, 0o600)
        except OSError as e:
            meta_tmp.unlink(missing_ok=True)
            final_zip.unlink(missing_ok=True)
            final_side.unlink(missing_ok=True)
            return {'ok': False, 'error': tr(f'Écriture du manifeste impossible : {redact_text(e)}', f'Cannot write the manifest: {redact_text(e)}')}
        self._prune(catalog_id, preserve_ids=preserve_ids)
        self._log('info', f'saves {catalog_id}: snapshot {sid} ({len(files)} fichiers, {reason})')
        return {'ok': True, 'id': sid, 'files': len(files)}

    def _prune(self, catalog_id, preserve_ids=None):
        rows = self.list(catalog_id)
        preserve = {str(x) for x in (preserve_ids or ()) if str(x)}
        # Two rotations of KEEP: automatic copies push out only automatic ones, so session ends never remove a manual or
        # safety copy. A snapshot being restored is never pruned: the next-oldest goes instead.
        keep, victims = runtime_limit('KEEP', KEEP), []
        for automatic in (True, False):
            kind = [r for r in rows if (str(r.get('reason') or '') in AUTOMATIC_REASONS) is automatic]   # newest first
            excess, free = max(0, len(kind) - keep), [r for r in kind if r['id'] not in preserve]
            victims += free[max(0, len(free) - excess):] if excess else []
        for old in victims:
            for ext in ('.zip', '.json', '.mtimes'):
                try:
                    (self._dest(catalog_id) / f"{old['id']}{ext}").unlink()
                except OSError:
                    pass
