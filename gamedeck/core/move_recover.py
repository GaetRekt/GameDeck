"""Startup recovery of interrupted game moves (split from move_manager for the size budget)."""
from pathlib import Path

from .move_delete import remove_tree
from .redaction import redact_text
from .i18n import tr


def recover_moves(self):
    if not self._recover_lock.acquire(blocking=False):
        return {'ok':True,'recovered':[],'failed':[],'skipped_active':[],'already_running':True}
    recovered=[]; failed=[]; skipped_active=[]
    try:
        for row in list(self.journal.load()):
            try:
                if self._is_active(row.get('id')):
                    skipped_active.append(row.get('game_id'))
                    continue
                src=Path(row['source']);dst=Path(row['dest']);gid=row['game_id'];phase=row.get('phase')
                # Never recover against a stale mountpoint left on the root filesystem.
                if self.storage is not None:
                    offline=[]
                    if not self.storage.external_path_available(src): offline.append('source')
                    if not self.storage.external_path_available(dst): offline.append('destination')
                    if offline:
                        failed.append({'row':row,'error':tr('Volume externe indisponible (', 'External volume unavailable (') + ', '.join(offline) + ')','offline':True})
                        continue
                game=self.library.get(gid)
                if phase in {'library-updated','restaged'} and game and Path(str(game.get('install_dir') or '')).resolve()==dst.resolve() and dst.is_dir():
                    if self.user: self.user.own(dst, recursive=True)
                    if phase == 'library-updated':
                        try:
                            self.restage_cb(game)
                        except Exception as e:
                            failed.append({'row':row,'error':'Restage recovery: '+redact_text(e)})
                            continue
                        row['phase']='restaged'; self._set_journal(row)
                    if src.is_dir(): remove_tree(self.storage,src)
                    self._drop_journal(row['id']); recovered.append(gid); continue
                # Earlier phases only own the destination staging.
                if dst.is_dir() and (not game or Path(str(game.get('install_dir') or '')).resolve()!=dst.resolve()):
                    remove_tree(self.storage,dst,ignore_errors=True)
                self._drop_journal(row['id']); recovered.append(gid)
            except Exception as e:
                failed.append({'row':row,'error':redact_text(e)})
        return {'ok':not failed,'recovered':recovered,'failed':failed,'skipped_active':skipped_active}
    finally:
        self._recover_lock.release()
