import hashlib
import json
import os
from .save_sync_shared import MAX_FILES, runtime_limit
from .redaction import redact_text
from .i18n import tr


class SaveSyncInventoryMixin:
    @staticmethod
    def _walk(root):
        files = []
        max_files = runtime_limit('MAX_FILES', MAX_FILES)
        if root.is_file():
            st = root.stat()
            return [(root.name, st.st_size, int(st.st_mtime_ns))], root.parent
        for base, dirs, names in os.walk(root, followlinks=False):
            dirs[:] = [d for d in dirs if not os.path.islink(os.path.join(base, d))]
            for n in names:
                fp = root.__class__(base) / n
                if fp.is_symlink() or not fp.is_file():
                    continue
                st = fp.stat()
                files.append((fp.relative_to(root).as_posix(), st.st_size, int(st.st_mtime_ns)))
                if len(files) > max_files:
                    raise RuntimeError(tr(f'Plus de {max_files} fichiers : dossier des sauvegardes mal défini ?', f'More than {max_files} files: wrong saves folder?'))
        return sorted(files), root

    @staticmethod
    def _fingerprint(files):
        h = hashlib.sha256()
        for rel, size, mtime in files:
            h.update(f'{rel}\0{size}\0{mtime}\n'.encode())
        return h.hexdigest()

    def list(self, catalog_id):
        d = self._dest(catalog_id)
        if not self._storage_available(d):
            return []
        rows = []
        def as_int(value, default=0):
            try:
                return int(value)
            except (TypeError, ValueError, OverflowError):
                return default
        for m in d.glob('*.json') if d.is_dir() else []:
            z = m.with_suffix('.zip')
            if self.user is not None and (self.user.file_error(m) or self.user.file_error(z)):
                continue
            try:
                from .user_context import active
                from .user_io import safe_read_text
                meta = json.loads(safe_read_text(m,ctx=active(),max_bytes=1024*1024,encoding='utf-8'))
            except (OSError, ValueError, PermissionError):
                continue
            if not z.is_file() or not isinstance(meta, dict):
                continue
            row = dict(meta)
            row['created_at'] = max(0, as_int(meta.get('created_at')))
            row['created_at_ns'] = max(0, as_int(meta.get('created_at_ns')))
            row['files'] = max(0, as_int(meta.get('files')))
            row['bytes_raw'] = max(0, as_int(meta.get('bytes_raw')))
            row['newest_mtime'] = max(0, as_int(meta.get('newest_mtime')))
            row['newest_mtime_ns'] = max(0, as_int(meta.get('newest_mtime_ns')))
            row['fingerprint'] = str(meta.get('fingerprint') or '')[:128]
            row['fingerprint_version'] = max(0, as_int(meta.get('fingerprint_version')))
            row['reason'] = str(meta.get('reason') or '')[:120]
            row['host'] = str(meta.get('host') or '')[:160]
            row['single_file'] = meta.get('single_file') is True
            try:
                archive_bytes = z.stat().st_size
                manifest_mtime_ns = int(m.stat().st_mtime_ns)
            except OSError:
                continue
            rows.append({**row, 'id': m.stem, 'bytes': archive_bytes, '_manifest_mtime_ns': manifest_mtime_ns})

        def order_key(row):
            created_ns = int(row.get('created_at_ns') or 0) or int(row.get('created_at') or 0) * 1_000_000_000
            return (created_ns, int(row.get('_manifest_mtime_ns') or 0), str(row.get('id') or ''))

        rows.sort(key=order_key, reverse=True)
        for row in rows:
            row.pop('_manifest_mtime_ns', None)
        return rows

    def status(self, catalog_id):
        """The saves' state of a game: ``state`` in words, ``state_id`` for another plugin (``not-set-up``, ``error``,
        ``no-local-save``, ``never-copied``, ``up-to-date``, ``newer-copy``, ``local-changes``).

        A game whose saves' folder is not set is « non configuré », not « erreur » — the
        folder was never refused, nothing failed. Only a folder set and refused, or the copies' place missing, is an error."""
        raw_path = str(self.extras.config(catalog_id).get('save_path') or '').strip()
        save, err = self.validate_save_path(raw_path) if raw_path else (None, '')
        dest_err=self.destination_error()
        backups = self.list(catalog_id) if not dest_err else []
        effective_err=err or dest_err
        out = {'ok': not bool(effective_err), 'save_path': str(save or ''), 'configured_path': raw_path,
               'dest': str(self._dest(catalog_id)), 'backups': backups, 'configured': bool(save), 'error': effective_err}
        def said(state_id, fr, en):
            out.update(state=tr(fr, en), state_id=state_id)
        if effective_err:
            said('error', 'erreur', 'error')
            return out
        if save:
            self._recover_interrupted_restore(save)
        if not save:
            said('not-set-up', 'non configuré', 'not set up')
            return out
        if not save.exists():
            said('no-local-save', 'aucune sauvegarde locale', 'no local save')
            return out
        try:
            files, _ = self._walk(save)
        except (OSError, RuntimeError) as e:
            said('error', 'erreur', 'error'); out.update(ok=False, error=redact_text(e)); return out
        newest_local_ns = max((f[2] for f in files), default=0)
        fp = self._fingerprint(files)
        last = backups[0] if backups else None
        if not last:
            said('never-copied', 'jamais sauvegardé', 'never backed up')
        elif last.get('fingerprint') == fp:
            said('up-to-date', 'à jour', 'up to date')
        elif any(b.get('fingerprint') == fp for b in backups[1:]):
            said('up-to-date', 'à jour', 'up to date')
            out['matches'] = next(b['id'] for b in backups[1:] if b.get('fingerprint') == fp)
        else:
            last_newest_ns = max(int(last.get('newest_mtime_ns') or 0), int(last.get('newest_mtime') or 0) * 1_000_000_000)
            if last_newest_ns > newest_local_ns:
                said('newer-copy', 'sauvegarde plus récente disponible', 'newer backup available')
            else:
                said('local-changes', 'modifications locales non sauvegardées', 'local changes not backed up')
        out['local_newest'] = newest_local_ns // 1_000_000_000
        out['local_newest_ns'] = newest_local_ns
        return out
