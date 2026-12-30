"""Private external-qBittorrent backup/restore lifecycle."""
from .i18n import tr

class QbitBackupMixin:
    def _save_external_backup(self):
        """Preserve the pre-managed external qBittorrent connection privately."""
        if self.is_managed() or self.external_backup.exists():
            return
        import json
        q = self._managed_cfg()
        payload = {
            'url': str(q.get('url') or ''),
            'username': str(q.get('username') or ''),
            'password': str(q.get('password') or ''),
        }
        self._ensure_dir(self.base, 0o700)
        self._write_text(self.external_backup, json.dumps(payload, ensure_ascii=False), 0o600)

    def _restore_external_backup(self):
        import json
        restored = None
        try:
            if self.user and self.user.file_error(self.external_backup):
                raise OSError(tr('Sauvegarde qBittorrent non fiable', 'Unreliable qBittorrent backup'))
            if self.user: text=self.user.read_text(self.external_backup,max_bytes=64*1024)
            else:
                from .user_io import safe_read_text
                text=safe_read_text(self.external_backup,max_bytes=64*1024)
            raw = json.loads(text)
            if isinstance(raw, dict):
                url = str(raw.get('url') or '').strip().rstrip('/')
                if not url or url.startswith(('http://', 'https://')):
                    restored = {
                        'url': url or 'http://127.0.0.1:8080',
                        'username': str(raw.get('username') or ''),
                        'password': str(raw.get('password') or ''),
                    }
        except (OSError, ValueError, TypeError):
            restored = None
        try:
            self.external_backup.unlink()
        except OSError:
            pass
        return restored
