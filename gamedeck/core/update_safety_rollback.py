"""Crash recovery and retryable rollback for update journals."""
import os
import shutil
import time
import uuid
from pathlib import Path
from .update_safety_shared import _remove_path
from .redaction import redact_text
from .i18n import tr


class UpdateSafetyRollbackMixin:
    @staticmethod
    def _restore_backup_copy(src: Path, dst: Path):
        """Restore one backup path without consuming the recovery copy.

        Keeping the backup intact until the *entire* rollback succeeds makes a
        partially failed rollback retryable and prevents the only good copy from
        disappearing after an earlier path was restored successfully.
        """
        src, dst = Path(src), Path(dst)
        if not (src.exists() or src.is_symlink()):
            raise RuntimeError(tr(f"Sauvegarde rollback manquante : {src}", f'Rollback backup missing: {src}'))
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_name(f".{dst.name}.gd-restore-{uuid.uuid4().hex}")
        try:
            if src.is_symlink():
                os.symlink(os.readlink(src), tmp)
            elif src.is_dir():
                shutil.copytree(src, tmp, symlinks=True, copy_function=shutil.copy2)
            else:
                shutil.copy2(src, tmp, follow_symlinks=False)
            if dst.is_dir() and not dst.is_symlink() and any(dst.iterdir()):
                # The update created a directory where a file/link used to be and the
                # user has since put files in it (saves, mods). Never rmtree those:
                # report an incomplete rollback and keep the backup instead.
                raise RuntimeError(tr(f"Dossier non vide créé après la mise à jour, conservé : {dst}", f'Non-empty folder created after the update, kept: {dst}'))
            _remove_path(dst)
            os.replace(tmp, dst)
        except BaseException:
            try:
                _remove_path(tmp)
            except Exception:
                pass
            raise

    def _rollback_dir(self, txdir, journal):
        txdir = Path(txdir)
        target = Path(journal["target"])
        errors = []
        for rel in sorted(journal.get("created") or [], key=lambda x: len(Path(x).parts), reverse=True):
            try:
                created=target/rel
                # Never recursively delete a directory created by the update during a
                # later manual rollback: the user may have added saves/mods there after
                # updating. Child files created by GameDeck are journaled separately and
                # removed first; the directory itself is removed only when now empty.
                if created.is_dir() and not created.is_symlink():
                    try:created.rmdir()
                    except OSError:pass
                elif not self._return_to_source(created, rel, journal):
                    self._remove(created)
            except Exception as ex:
                detail = f"remove {rel}: {redact_text(ex)}"
                errors.append(detail)
                self._log("error", f"rollback {detail}")
        # Restore deepest paths first. Backups are copied, not moved, so a failure on
        # a later path cannot make a retry destroy an already-restored file.
        for rel in sorted(journal.get("backed") or [], key=lambda x: len(Path(x).parts), reverse=True):
            out = target / rel
            b = self._backup_root(txdir, journal) / rel
            try:
                if b.exists() or b.is_symlink():
                    self._return_to_source(out, rel, journal)  # payload that replaced it, if moved
                self._restore_entry(b, out, journal)
            except Exception as ex:
                detail = f"restore {rel}: {redact_text(ex)}"
                errors.append(detail)
                self._log("error", f"rollback {detail}")
        if errors:
            journal["rollback_errors"] = errors[-50:]
            try:
                self._save_journal(txdir, journal)
            except Exception:
                pass
            raise RuntimeError(tr(f"Rollback incomplet ({len(errors)} erreur(s)) : {errors[0]}", f'Incomplete rollback ({len(errors)} error(s)): {errors[0]}'))
        journal.pop("rollback_errors", None)
        journal["state"] = "rolled-back"
        journal["rolled_back_at"] = time.time()
        self._save_journal(txdir, journal)


    @staticmethod
    def _unstarted_tx(txdir):
        txdir = Path(txdir)
        if (txdir / "journal.json").exists() or (txdir / "ops.jsonl").exists() or txdir.is_symlink():
            return False
        backup = txdir / "backup"
        return not backup.exists() or (backup.is_dir() and not backup.is_symlink() and not any(backup.iterdir()))

    def _orphan(self, txdir, reason):
        dest = self.orphaned / f"{Path(txdir).name}-{time.time_ns()}"
        try:
            os.replace(txdir, dest)
        except OSError:
            dest = Path(txdir)
        self._log("error", f"{reason} — sauvegarde conservée dans {dest}")
        return dest

    def recover_active(self):
        recovered = 0
        for txdir in list(self.active.iterdir() if self.active.exists() else []):
            if not txdir.is_dir():
                continue
            if self._unstarted_tx(txdir):
                shutil.rmtree(txdir, ignore_errors=True)  # crash inside _begin(): nothing was touched
                continue
            try:
                journal = self._load_journal(txdir)
                if journal.get("state") == "committed":
                    self._drop_backup_root(journal); shutil.rmtree(txdir, ignore_errors=True)
                    continue
                if journal.get("state") == "snapshot":
                    snap_name = Path(str(journal.get("snapshot_id") or "")).name
                    if not snap_name or snap_name != str(journal.get("snapshot_id") or ""):
                        raise RuntimeError(tr('Copie en attente illisible', 'The pending copy is unreadable'))
                    dest = self.snapshots / snap_name
                    if dest.exists():
                        raise RuntimeError(tr(f'Une copie en attente existe déjà : {snap_name}', f'A pending copy is already there: {snap_name}'))
                    os.replace(txdir, dest)
                    self._log("warning", f"Snapshot de mise à jour finalisé après redémarrage : {snap_name}")
                    continue
                if journal.get("state") == "applying":
                    self._rollback_dir(txdir, journal)
                    recovered += 1
                    self._log("warning", f"Mise à jour interrompue restaurée automatiquement : {journal.get('txid')}")
                self._drop_backup_root(journal); shutil.rmtree(txdir, ignore_errors=True)
            except Exception as ex:
                # Never guess how to restore from a broken journal. Keep the evidence.
                dest = self.orphaned / f"{txdir.name}-{time.time_ns()}"
                try:
                    os.replace(txdir, dest)
                except OSError:
                    pass
                self._log("error", f"Journal de mise à jour illisible, conservé dans orphaned : {redact_text(ex)}")
        return recovered
