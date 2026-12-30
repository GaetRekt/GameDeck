"""Session expiry, race-safe shutdown and one-shot result retention."""
import threading
import time

from .pairing_common import RESULT_GRACE


class PairingLifecycleMixin:
    def _schedule_wipe(self, session, delay):
        generation = int(session.get("_result_wipe_generation") or 0) + 1
        session["_result_wipe_generation"] = generation

        def wipe():
            with self._lock:
                if session.get("_result_wipe_generation") != generation:
                    return
                session["result"] = None
        timer = threading.Timer(max(0.0, float(delay)), wipe)
        timer.daemon = True
        timer.start()

    def _expire_later(self, session):
        while True:
            with self._lock:
                if self._session is not session or session["status"] != "waiting":
                    return
                left = session["expires_at"] - time.time()
                if left <= 0:
                    session["status"] = "expired"
                    self._stop_async()
                    return
            time.sleep(min(1.0, max(0.05, left)))

    def _stop_async(self):
        server, self._server = self._server, None
        if server is not None:
            getattr(self, '_portal_close', lambda: None)()   # the phone portal: the page has gone
            threading.Thread(target=lambda: (server.shutdown(), server.server_close()), daemon=True).start()

    def stop(self, sid=""):
        sid = str(sid or "")
        with self._lifecycle:
            with self._lock:
                current = self._session
                if sid and (not current or current.get("id") != sid):
                    return {"ok": True, "stopped": False, "reason": "session-mismatch"}
                if current and current.get("status") == "waiting":
                    current["status"] = "cancelled"
                self._stop_async()
            return {"ok": True, "stopped": True}

    def status(self, sid=""):
        with self._lock:
            session = self._session
            if not session or (sid and session["id"] != sid):
                return {"ok": False, "status": "none"}
            if session["status"] == "waiting" and time.time() > session["expires_at"]:
                session["status"] = "expired"
                self._stop_async()
            result = session["result"]
            if session["status"] == "done" and result is not None:
                now = time.time()
                if "result_read_at" not in session:
                    session["result_read_at"] = now
                    self._schedule_wipe(session, RESULT_GRACE + 0.5)
                if now - session["result_read_at"] > RESULT_GRACE:
                    session["result"] = None
                    result = None
            return {
                "ok": True, "id": session["id"], "purpose": session["purpose"],
                "status": session["status"], "error": session["error"],
                "expires_at": int(session["expires_at"]), "result": result,
            }
