"""Inside an update transaction: take away files of the previous version the new one no longer has."""
from pathlib import Path

from .safety import is_within
from .update_safety_shared import MAX_OVERLAY_ENTRIES


class UpdateSafetyRetireMixin:
    def _retire_old(self, txdir, journal, dst, retire, touched):
        """Each file goes to the rollback backup exactly like a replaced one, so a failed update, a
        rollback or a kept snapshot brings it back. Only when that backup is a rename on the game's
        disk: copying the old version elsewhere would need space the plan never counted."""
        if not retire or journal.get('backup_mode') != 'move':
            return []
        dst, done = Path(dst), []
        for rel in list(retire)[:MAX_OVERLAY_ENTRIES]:
            out = dst / rel
            if not self._safe_rel(rel) or str(out.absolute()) in touched or not is_within(out, dst) or out.is_symlink() or not out.is_file():
                continue
            self._overlay_backup(txdir, journal, out, dst)
            done.append(rel)
        # Folders the old version leaves empty go too; a rollback recreates them with their files.
        for folder in sorted({(dst / rel).parent for rel in done}, key=lambda p: -len(p.parts)):
            while folder != dst and is_within(folder, dst):
                try:
                    folder.rmdir()
                except OSError:
                    break
                folder = folder.parent
        journal['retired_count'] = len(done)
        return done
