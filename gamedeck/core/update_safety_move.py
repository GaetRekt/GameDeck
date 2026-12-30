"""move-mode overlays for disposable staging trees.

Copy-mode overlays need the payload *and* a copy of every overwritten file on top of the
staging tree: a 170 GB LinuxRuleZ reinstall needed ~3x its size free and copied hundreds
of GB. When the staging tree is disposable (YSI/archive extraction work dirs) and on the
destination filesystem, files are moved into place and overwritten files are moved into
the rollback backup instead. The transaction stays journaled and crash-recoverable:

* a backed path is journaled (fsync) *before* it is renamed, so after a crash a journaled
  path whose backup is absent was never moved and is still the original;
* rollback renames backups back (no copy, no extra space) and is retryable;
* the backup lives in the transaction directory when the GameDeck state is on the same
  filesystem, otherwise in a hidden ``.gd-rollback-<tx>`` sibling of the game folder.
"""
import os
import shutil
from pathlib import Path

from .update_safety_shared import _remove_path
from .i18n import tr

ROLLBACK_PREFIX = '.gd-rollback-'


class UpdateSafetyMoveMixin:
    def _init_overlay_mode(self, txdir, journal, src, dst, move_source=False, keep_snapshot=False):
        place = 'move' if move_source and self._same_filesystem(src, dst) else 'copy'
        backup, external = 'copy', ''
        if place == 'move':
            if self._same_filesystem(self.active, dst):
                backup = 'move'
            elif not keep_snapshot and self._same_filesystem(Path(dst).parent, dst):
                ext = Path(dst).absolute().parent / f'{ROLLBACK_PREFIX}{Path(txdir).name}'
                backup, external = 'move', str(ext)
        journal.update(place_mode=place, backup_mode=backup, backup_dir=external, source=str(Path(src).absolute()) if place == 'move' else '')
        self._save_journal(txdir, journal)  # journaled before it exists: a crash never leaks it
        if external:
            Path(external).mkdir(mode=0o700)
        return journal

    @staticmethod
    def _backup_root(txdir, journal):
        ext = str((journal or {}).get('backup_dir') or '')
        if not ext:
            return Path(txdir) / 'backup'
        p, target = Path(ext), Path(str(journal.get('target') or ''))
        if not p.is_absolute() or p.parent != target.parent or not p.name.startswith(ROLLBACK_PREFIX) or p.is_symlink():
            raise RuntimeError(tr('Dossier de rollback invalide dans le journal de mise à jour', 'Invalid rollback folder in the update journal'))
        return p

    def _overlay_backup(self, txdir, journal, out, target):
        if journal.get('backup_mode') != 'move':
            return self._backup_existing(txdir, journal, out, target)
        out, target = Path(out), Path(target)
        if not (out.exists() or out.is_symlink()):
            return
        rel = str(out.relative_to(target))
        if rel in (journal.get('_seen') or {}).get('backed', journal['backed']):
            return
        b = self._backup_root(txdir, journal) / rel
        b.parent.mkdir(parents=True, exist_ok=True)
        self._record_unique(txdir, journal, 'backed', rel)  # durable before the rename
        os.replace(out, b)

    def _overlay_place(self, item, out, journal):
        if journal.get('place_mode') == 'move':
            Path(out).parent.mkdir(parents=True, exist_ok=True)
            os.replace(item, out)
        else:
            self._copy_atomic(item, out)

    @staticmethod
    def _return_to_source(out, rel, journal):
        """Move-mode rollback: give a placed payload file back to the staging tree.

        A torrent payload is the download itself; deleting it on rollback would force a
        re-download. Only a path whose staging slot is empty was moved from there."""
        out, src = Path(out), str((journal or {}).get('source') or '')
        if (journal or {}).get('place_mode') != 'move' or not src or not (out.is_symlink() or out.is_file()):
            return False
        back = Path(src) / rel
        if back.exists() or back.is_symlink() or not Path(src).is_dir() or Path(src).is_symlink():
            return False
        back.parent.mkdir(parents=True, exist_ok=True)
        os.replace(out, back)
        return True

    def _restore_entry(self, b, out, journal):
        if (journal or {}).get('backup_mode') != 'move':
            return self._restore_backup_copy(b, out)
        b, out = Path(b), Path(out)
        if not (b.exists() or b.is_symlink()):
            return  # journaled but never moved, or already restored by a previous retry
        if out.is_dir() and not out.is_symlink() and any(out.iterdir()):
            raise RuntimeError(tr(f"Dossier non vide créé après la mise à jour, conservé : {out}", f'Non-empty folder created after the update, kept: {out}'))
        out.parent.mkdir(parents=True, exist_ok=True)
        _remove_path(out)
        os.replace(b, out)

    def _drop_backup_root(self, journal):
        ext = str((journal or {}).get('backup_dir') or '')
        if ext:
            try:
                root = self._backup_root('', journal)
            except RuntimeError:
                return
            shutil.rmtree(root, ignore_errors=True)


__all__ = ['ROLLBACK_PREFIX', 'UpdateSafetyMoveMixin']
