from __future__ import annotations
import os
import shutil
import time
import uuid
from pathlib import Path

from .safety import is_within, safe_id
from .redaction import redact_text
from .update_safety_journal import UpdateSafetyJournalMixin
from .i18n import tr


class UpdateSafetyOverlayMixin(UpdateSafetyJournalMixin):
    def apply_overlay(self, src, dst, txid="update", metadata=None, keep_snapshot=False, snapshot_key="", plan=None, progress_cb=None, move_source=False, retire=()):
        src, dst = Path(src), Path(dst)
        busy_key = self._target_enter(dst)
        try:
            dst.mkdir(parents=True, exist_ok=True)
            if not dst.is_dir() or dst.is_symlink():
                raise RuntimeError(tr(f"Destination overlay invalide : {dst}", f'Invalid overlay destination: {dst}'))
            plan = dict(plan or self.plan_overlay_storage(src, dst, move_source=move_source, keep_snapshot=keep_snapshot))
            self.ensure_space(plan)
            txdir, journal = self._begin(txid, dst, metadata, plan)
            touched = set(); self._init_overlay_mode(txdir, journal, src, dst, move_source, keep_snapshot)
            try:
                entries = sorted(src.rglob("*"), key=lambda x: (len(x.relative_to(src).parts), str(x.relative_to(src)).lower()))
                total_entries = len(entries)
                last_progress_at = 0.0
                last_progress_pct = -1.0
                for index, item in enumerate(entries):
                    relp = item.relative_to(src)
                    if progress_cb and total_entries:
                        now = time.monotonic()
                        pct = index * 100.0 / total_entries
                        if pct - last_progress_pct >= 1.0 or now - last_progress_at >= 0.5:
                            last_progress_pct, last_progress_at = pct, now
                            try:
                                progress_cb(index, total_entries, str(relp))
                            except Exception:
                                pass
                    rel = str(relp)
                    out = dst / relp
                    if not is_within(out, dst):
                        raise RuntimeError(tr(f"Chemin overlay refusé : {rel}", f'Overlay path refused: {rel}'))
                    if item.is_symlink():
                        resolved = (item.parent / os.readlink(item)).resolve()
                        if not is_within(resolved, src, allow_equal=True):
                            raise RuntimeError(tr(f"Lien overlay refusé : {rel}", f'Overlay link refused: {rel}'))
                        existed = out.exists() or out.is_symlink()
                        if existed:
                            self._overlay_backup(txdir, journal, out, dst)
                            self._remove(out)
                        else:
                            self._record_unique(txdir, journal, "created", rel)
                        self._overlay_place(item, out, journal)
                        self._record_unique(txdir, journal, "touched", rel)
                        touched.add(str(out.absolute()))
                        continue
                    if item.is_dir():
                        if out.is_symlink() or (out.exists() and not out.is_dir()):
                            self._overlay_backup(txdir, journal, out, dst)
                            self._remove(out)
                        if not out.exists():
                            self._record_unique(txdir, journal, "created", rel)
                            out.mkdir(parents=True, exist_ok=True)
                        continue
                    if not item.is_file():
                        continue
                    existed = out.exists() or out.is_symlink()
                    if existed:
                        self._overlay_backup(txdir, journal, out, dst)
                        if out.is_dir() or out.is_symlink():
                            self._remove(out)
                    else:
                        self._record_unique(txdir, journal, "created", rel)
                    self._overlay_place(item, out, journal)
                    self._record_unique(txdir, journal, "touched", rel)
                    touched.add(str(out.absolute()))

                if progress_cb and total_entries:
                    try:
                        progress_cb(total_entries, total_entries, "")
                    except Exception:
                        pass
                retired = self._retire_old(txdir, journal, dst, retire, touched); journal["committed_at"] = time.time()
                snapshot_id = ""
                key = safe_id(snapshot_key or (metadata or {}).get("game_id") or txid)
                journal["snapshot_key"] = key
                if keep_snapshot:
                    snap = self.snapshots / f"{key}-{time.time_ns()}-{uuid.uuid4().hex[:8]}"
                    # Persist final snapshot state *before* the directory rename. If the
                    # process dies here, recover_active() finishes the move on next start.
                    journal.update(state="snapshot", snapshot_id=snap.name, source="")  # later rollbacks never touch staging
                    self._save_journal(txdir, journal)
                    os.replace(txdir, snap)
                    snapshot_id = snap.name
                    # The update is committed once the transaction directory has moved
                    # to snapshots. Snapshot pruning is housekeeping only: never route a
                    # cleanup failure into the destructive rollback handler below, which
                    # no longer owns ``txdir`` after the rename.
                    try:
                        self.prune_snapshots(key, keep=1, exclude=snapshot_id)
                    except Exception as ex:
                        self._log("warning", f"Snapshot conservé mais ancien backup non purgé : {redact_text(ex)}")
                else:
                    journal["state"] = "committed"
                    self._save_journal(txdir, journal)
                    self._drop_backup_root(journal); shutil.rmtree(txdir, ignore_errors=True)
                    # An older snapshot now describes a pre-previous state: rolling it
                    # back over this update would mix two versions. Drop it.
                    try:
                        self.prune_snapshots(key, keep=0)
                    except Exception as ex:
                        self._log("warning", f"Ancienne sauvegarde de mise à jour non purgée : {redact_text(ex)}")
                manifest_id = ""
                try:
                    manifest_id = self.record_update_manifest(key, journal)
                except Exception as ex:
                    self._log("warning", f"Mise à jour appliquée mais manifeste léger non enregistré : {redact_text(ex)}")
                return {"touched": touched, "plan": plan, "snapshot_id": snapshot_id, "manifest_id": manifest_id, "retired": retired}
            except BaseException:
                try:
                    self._rollback_dir(txdir, journal)
                except Exception as rex:
                    # An earlier version kept the backup only for crash recovery; the in-process path
                    # still rmtree'd it after a failed rollback. Keep it for recovery.
                    self._orphan(txdir, f"rollback incomplet après échec de mise à jour : {rex}")
                else:
                    self._drop_backup_root(journal); shutil.rmtree(txdir, ignore_errors=True)
                raise
        finally:
            self._target_leave(busy_key)

    def apply_file(self, src, dst, txid="update", metadata=None, keep_snapshot=False, snapshot_key=""):
        src, dst = Path(src), Path(dst)
        # Reuse the directory transaction engine so crash recovery and snapshots have
        # exactly the same semantics as archive/YSI overlays.
        stage = self.root / "file-stage" / f"{safe_id(txid)}-{uuid.uuid4().hex[:8]}"
        stage.mkdir(parents=True, exist_ok=False)
        try:
            staged = stage / dst.name
            if src.is_symlink():
                os.symlink(os.readlink(src), staged)
            else:
                shutil.copy2(src, staged, follow_symlinks=False)
            return self.apply_overlay(stage, dst.parent, txid, metadata, keep_snapshot, snapshot_key)
        finally:
            shutil.rmtree(stage, ignore_errors=True)

