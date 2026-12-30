"""Durable download-job state/history behavior."""
import asyncio
import time
import uuid
from pathlib import Path

from .download_common import FINISHED
from .download_moving import DownloadMovingMixin
from .redaction import redact_text
from .i18n import tr


class DownloadStateMixin(DownloadMovingMixin):
    KEEP_FINISHED = 40

    def _recover_interrupted(self):
        """Mark coroutine-owned jobs interrupted by a Decky/GameDeck restart — or by the console turned off."""
        from .runtime_health import interrupted_words
        cause = interrupted_words(Path(self.store.path).parent)
        def fn(rows):
            changed = False
            for row in rows if isinstance(rows, list) else []:
                if not isinstance(row, dict):
                    continue
                if row.get("error"):
                    clean = redact_text(row.get("error"))
                    if clean != row.get("error"):
                        row["error"] = clean
                        changed = True
                if row.get("status") in (
                    "queued", "downloading", "verifying", "paused", "installing"
                ):
                    row["status"] = "error"
                    row["interrupted"] = True
                    row["error"] = tr(f'{cause[0]} · reprendre l’installation depuis la fiche du jeu', f'{cause[1]} · start the install again from the game page')
                    changed = True
            return rows if changed else None
        try:
            self.store.mutate(fn);self.recovery_error=''
        except Exception as exc:
            self.recovery_error=redact_text(f'{type(exc).__name__}: {exc}')

    def clear_finished(self):
        removed = {"count": 0}
        def mut(rows):
            keep = [row for row in rows if row.get("status") not in FINISHED]
            removed["count"] = len(rows) - len(keep)
            rows[:] = keep
        self.store.mutate(mut)
        return removed["count"]

    def _patch(self, did, **changes):
        if "error" in changes:
            changes["error"] = redact_text(changes.get("error"))
        changes = self._to_write(did, changes)
        if changes is None:
            return
        def fn(rows):
            for row in rows:
                if row.get("id") == did:
                    row.update(changes)
        self.store.mutate(fn)

    def _append(self, row):
        self._told(row.get("id"), row.get("status"))
        def fn(rows):
            rows.append(row)
            finished = [item for item in rows if item.get("status") in FINISHED]
            for old in finished[:-self.KEEP_FINISHED]:
                rows.remove(old)
        self.store.mutate(fn)

    async def _aappend(self, row):
        return await asyncio.to_thread(self._append, row)

    async def _apatch(self, did, **changes):
        return await asyncio.to_thread(self._patch, did, **changes)

    async def _aget(self, did):
        return await asyncio.to_thread(self.get, did)

    def begin(self, kind, title, target=""):
        did = str(uuid.uuid4())
        row={
            "id": did, "title": title, "target": str(target), "status": "queued",
            "progress": 0, "type": kind, "created_at": int(time.time()),
        }
        try:
            cb=getattr(self,'certification_run_id_cb',None);rid=str(cb() or '') if callable(cb) else ''
            if rid:row['cert_run_id']=rid[:120]
        except Exception:pass
        self._append(row)
        return did

    def get(self, did):
        return next((item for item in self.list() if item.get("id") == did), None)

    def patch(self, did, **changes):
        self._patch(did, **changes)

    def complete(self, did):
        self._patch(did, status="complete", progress=100)

    def fail(self, did, error):
        self._patch(did, status="error", error=str(error))
