from __future__ import annotations
import json
import os
import re
import shutil
import stat
import tempfile
import threading
import time
import uuid
from pathlib import Path
from .safety import is_within, safe_id
from .update_safety_shared import RESERVE_BYTES, MAX_OVERLAY_ENTRIES, _LIST_KEYS, _remove_path
from .i18n import tr


class UpdateSafetySnapshotMixin:
    def list_snapshots(self, key=""):
        key = safe_id(key) if key else ""
        # Snapshot dirs are "<key>-<ns>-<hex8>": a plain prefix test made game "foo"
        # see (and prune!) the snapshots of game "foo-bar".
        name_re = re.compile(r"^" + re.escape(key) + r"-\d+-[0-9a-f]{8}$") if key else None
        rows = []
        for d in self.snapshots.iterdir() if self.snapshots.exists() else []:
            if not d.is_dir():
                continue
            try:
                j = self._load_json(d / "journal.json")  # header only: cheap listing
            except Exception:
                continue
            if j.get("state") != "snapshot":
                continue
            if key:
                recorded = str(j.get("snapshot_key") or "")
                meta_key = safe_id((j.get("metadata") or {}).get("game_id") or "") if (j.get("metadata") or {}).get("game_id") else ""
                if recorded:
                    if recorded != key:
                        continue
                elif not (meta_key == key or name_re.match(d.name)):
                    continue
            rows.append({
                "id": d.name,
                "created_at": float(j.get("committed_at") or j.get("started_at") or 0),
                "target": j.get("target"),
                "metadata": j.get("metadata") or {},
                "plan": j.get("plan") or {},
                "files": int(j.get("touched_count") or len(j.get("touched") or [])),
            })
        rows.sort(key=lambda x: x["created_at"], reverse=True)
        return rows

    def prune_snapshots(self, key, keep=1, exclude=""):
        rows = self.list_snapshots(key)
        # ``exclude`` is normally the just-created newest snapshot and counts toward
        # the requested total. Without an exclude, keep the newest ``keep`` rows.
        kept = 1 if exclude else 0
        for row in rows:
            if row["id"] == exclude:
                continue
            if kept < max(0, int(keep)):
                kept += 1
                continue
            shutil.rmtree(self.snapshots / row["id"], ignore_errors=True)

    def status(self):
        def count_dirs(p):
            try:return sum(1 for x in p.iterdir() if x.is_dir())
            except OSError:return 0
        return {
            'ok':True,'recovered_on_start':int(getattr(self,'last_recovered',0) or 0),
            'active_transactions':count_dirs(self.active),'snapshots':count_dirs(self.snapshots),
            'orphaned_transactions':count_dirs(self.orphaned),
            'update_manifests':len(self.list_manifests()),
        }

    def clear_snapshots(self, key=''):
        rows=self.list_snapshots(key) if key else self.list_snapshots()
        removed=0
        for row in rows:
            try:
                shutil.rmtree(self.snapshots/row['id'])
                removed+=1
            except OSError:pass
        return {'ok':True,'removed':removed}

    def snapshot_info(self, snapshot_id):
        name = Path(str(snapshot_id or "")).name
        if not name or name != str(snapshot_id):
            raise RuntimeError(tr('Copie de la version précédente illisible', 'The copy of the former version is unreadable'))
        d = self.snapshots / name
        if not d.is_dir():
            raise RuntimeError(tr('Copie de la version précédente introuvable', 'The copy of the former version is missing'))
        j = self._load_journal(d)
        if j.get("state") != "snapshot":
            raise RuntimeError(tr('Copie de la version précédente incomplète', 'The copy of the former version is incomplete'))
        return {"id": name, "path": str(d), "journal": j, "metadata": dict(j.get("metadata") or {})}

    def rollback_snapshot(self, snapshot_id):
        info = self.snapshot_info(snapshot_id)
        d = Path(info["path"])
        j = info["journal"]
        self._rollback_dir(d, j)
        meta = dict(info.get("metadata") or {})
        shutil.rmtree(d, ignore_errors=True)
        return {"ok": True, "metadata": meta, "target": j.get("target")}
