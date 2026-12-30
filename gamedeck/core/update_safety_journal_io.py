"""Durable update journal creation, replay and backup recording."""
import json
import os
import shutil
import stat
import posixpath
import time
import uuid
from pathlib import Path
from .safety import safe_id
from .update_safety_shared import _LIST_KEYS, MAX_OVERLAY_ENTRIES; from .redaction import redact_text;from .i18n import tr


class UpdateSafetyJournalIOMixin:
    def _begin(self, txid, target, metadata, plan):
        txdir = self.active / f"{safe_id(txid)}-{time.time_ns()}-{uuid.uuid4().hex[:8]}"
        backup = txdir / "backup"
        backup.mkdir(parents=True, exist_ok=False);os.chmod(txdir,0o700);os.chmod(backup,0o700)
        journal = {
            "schema": 2,
            "id": txdir.name,
            "txid": str(txid),
            "snapshot_key": "",
            "state": "applying",
            "target": str(Path(target).absolute()),
            "created": [],
            "backed": [],
            "touched": [],
            "started_at": time.time(),
            "metadata": dict(metadata or {}),
            "plan": dict(plan or {}),
            "_oplog": True,
            "_seen": {k: set() for k in _LIST_KEYS},
        }
        self._save_journal(txdir, journal)
        return txdir, journal

    def _save_journal(self, txdir, journal):
        """Persist the journal header.

        Schema 2 journals keep their path lists in ``ops.jsonl`` (append-only), so the
        header stays a few hundred bytes. Rewriting the whole journal + fsync for every
        file made a 50k-file update O(n²) in I/O (gigabytes of rewrites)."""
        data = {k: v for k, v in journal.items() if not k.startswith("_")}
        if journal.get("_oplog"):
            for key in _LIST_KEYS:
                data.pop(key, None)
                data[f"{key}_count"] = len(journal.get(key) or [])
        self._atomic_json(Path(txdir) / "journal.json", data)

    @staticmethod
    def _append_op(txdir, key, value, durable=True):
        path=Path(txdir)/"ops.jsonl";flags=os.O_WRONLY|os.O_CREAT|os.O_APPEND|getattr(os,'O_CLOEXEC',0)|getattr(os,'O_NOFOLLOW',0)
        fd=os.open(path,flags,0o600)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):raise RuntimeError(tr('Journal ops non régulier', 'Ops journal not regular'))
            os.write(fd,(json.dumps({"k":key,"v":value},ensure_ascii=False)+"\n").encode('utf-8','backslashreplace'))
            if durable:os.fsync(fd)
        finally:os.close(fd)

    @staticmethod
    def _safe_rel(value):
        raw=str(value or '').replace('\\','/');norm=posixpath.normpath(raw)
        return bool(raw and raw not in {'.','..'} and not raw.startswith('/') and norm==raw and '..' not in raw.split('/'))

    def _load_journal(self, txdir):
        """Header + replay of the op log. Legacy (schema 1) journals carry their
        lists inline and have no op log; both forms are merged transparently."""
        txdir = Path(txdir)
        st=txdir.stat(follow_symlinks=False)
        if not stat.S_ISDIR(st.st_mode) or st.st_uid!=os.geteuid() or st.st_mode&0o022:
            raise RuntimeError(tr('Répertoire de transaction non fiable', 'Untrusted transaction folder'))
        journal = self._load_json(txdir / "journal.json")
        if not isinstance(journal, dict):raise RuntimeError(tr("Journal de mise à jour invalide", 'Invalid update journal'))
        old=journal.get("rollback_errors");clean=[redact_text(x) for x in old] if isinstance(old,list) else (redact_text(old) if old is not None else old)
        if "rollback_errors" in journal and clean!=old:journal["rollback_errors"]=clean;self._atomic_json(txdir/"journal.json",journal)
        seen = {}
        for key in _LIST_KEYS:
            rows = [str(x) for x in (journal.get(key) or [])]
            if any(not self._safe_rel(x) for x in rows):raise RuntimeError(tr("Chemin dangereux dans le journal de mise à jour", 'Unsafe path in the update journal'))
            journal[key] = rows
            seen[key] = set(rows)
        log = txdir / "ops.jsonl"
        if log.exists():
            journal["_oplog"] = True
            # Replay incrementally: a legitimate large update can journal hundreds of
            # thousands of paths, and a corrupted file must not force the whole log into RAM.
            # Each overlay entry can contribute at most one op per list key.
            max_ops = MAX_OVERLAY_ENTRIES * len(_LIST_KEYS) + 1024
            def replay(index,line,last=False):
                if index>max_ops:raise RuntimeError(tr("Journal de mise à jour anormalement volumineux", 'Update journal abnormally large'))
                if len(line)>1024*1024:raise RuntimeError(tr("Ligne de journal de mise à jour anormalement volumineuse", 'Update journal line abnormally large'))
                try:op=json.loads(line)
                except ValueError as exc:
                    if last and not line.endswith("\n"):return  # only a torn final write is crash-safe to ignore
                    raise RuntimeError(tr(f'Journal de mise à jour corrompu à la ligne {index}', f'Update journal corrupt at line {index}')) from exc
                key,value=op.get("k"),op.get("v")
                if key in seen and isinstance(value,str):
                    if not self._safe_rel(value):raise RuntimeError(tr("Chemin dangereux dans ops.jsonl", 'Unsafe path in ops.jsonl'))
                    if value not in seen[key]:seen[key].add(value);journal[key].append(value)
            pending=None;flags=os.O_RDONLY|getattr(os,'O_CLOEXEC',0)|getattr(os,'O_NOFOLLOW',0);fd=os.open(log,flags)
            try:
                if not stat.S_ISREG(os.fstat(fd).st_mode):raise RuntimeError(tr("Journal ops non régulier", 'Ops journal not regular'))
                with os.fdopen(fd,"r",encoding="utf-8",errors="replace") as fh:
                    fd=-1
                    for index,line in enumerate(fh,1):
                        if pending:replay(*pending)
                        pending=(index,line)
                if pending:replay(*pending,last=True)
            finally:
                if fd>=0:os.close(fd)
        elif int(journal.get("schema") or 1) >= 2:
            journal["_oplog"] = True
        journal["_seen"] = seen
        return journal

    def _record_unique(self, txdir, journal, key, value):
        seen = journal.setdefault("_seen", {})
        if key not in seen:
            seen[key] = set(journal[key])
        if value in seen[key]:
            return
        # Durable before the path is modified; "touched" is informational only.
        if journal.get("_oplog"):
            self._append_op(txdir, key, value, durable=key != "touched")
            seen[key].add(value)
            journal[key].append(value)
        else:
            seen[key].add(value)
            journal[key].append(value)
            self._save_journal(txdir, journal)

    def _backup_existing(self, txdir, journal, out, target):
        out, target = Path(out), Path(target)
        if not (out.exists() or out.is_symlink()):
            return
        rel = str(out.relative_to(target))
        if rel in (journal.get("_seen") or {}).get("backed", journal["backed"]):  # O(1) set, not O(n) list
            return
        b = Path(txdir) / "backup" / rel
        b.parent.mkdir(parents=True, exist_ok=True)
        if out.is_symlink():
            os.symlink(os.readlink(out), b)
        elif out.is_dir():
            shutil.copytree(out, b, symlinks=True, copy_function=shutil.copy2)
        else:
            shutil.copy2(out, b, follow_symlinks=False)
        # Journal the backup before the original path is touched.
        self._record_unique(txdir, journal, "backed", rel)

