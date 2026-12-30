import threading
from pathlib import Path

from ..downloaders.qbittorrent import QBittorrentClient
from .redaction import redact_text
from .i18n import tr


class QbitService:
    def __init__(self, settings, download_root, pipeline=None):
        self.settings = settings
        self.root = Path(download_root)
        self.pipeline = pipeline  # set by the app so manual magnets become tracked jobs
        self._client = None
        self._key = None
        self._lock = threading.Lock()
        self.last_error = ''

    def client(self):
        """Return a cached client; a new one is built when the settings change."""
        q = self.settings.get()["qbittorrent"]
        key = (q.get("url", ""), q.get("username", ""), q.get("password", ""))
        with self._lock:
            if self._client is None or key != self._key:
                self._client = QBittorrentClient(*key)
                self._key = key
            return self._client

    @staticmethod
    def _candidate(config):
        q = dict(config or {})
        url = str(q.get("url") or "").strip().rstrip("/")
        username = str(q.get("username") or "")
        password = str(q.get("password") or "")
        if not url.startswith(("http://", "https://")):
            return None, tr('URL qBittorrent invalide (http:// ou https:// requis)', 'Invalid qBittorrent URL (http:// or https:// needed)')
        return {"url": url, "username": username, "password": password}, ""

    def test_config(self, config, timeout=8):
        """Test a candidate WebUI configuration without mutating persisted settings.

        This is deliberately separate from :meth:`test`: the controller UI can validate
        an external qBittorrent first and only save it after a successful login.
        """
        q, error = self._candidate(config)
        if error:
            return {"ok": False, "error": error, "saved": False}
        try:
            c = QBittorrentClient(q["url"], q["username"], q["password"], timeout=max(2, min(20, int(timeout or 8))))
            c.login()
            return {"ok": True, "webapi": c.webapi_version(), "url": q["url"], "saved": False}
        except Exception as e:
            return {"ok": False, "error": redact_text(e), "url": q["url"], "saved": False}

    def test(self):
        try:
            c = self.client()
            c.login()
            return {"ok": True, "webapi": c.webapi_version()}
        except Exception as e:
            return {"ok": False, "error": redact_text(e)}

    def add(self, magnet):
        if not isinstance(magnet, str) or not magnet.startswith("magnet:?"):
            return {"ok": False, "error": "Invalid magnet URI"}
        if self.pipeline is not None:
            return self.pipeline.enqueue({"title": "Magnet manuel", "provider": "manual", "kind": "torrent", "uri": magnet.strip()})
        try:
            self.client().add_magnet(magnet, self.root)
            return {"ok": True}
        except Exception as e:
            return {"ok": False, "error": redact_text(e)}

    def add_file(self, path):
        if self.pipeline is None:return {"ok":False,"error":tr("Pipeline torrent indisponible", 'Torrent pipeline unavailable')}
        from .user_context import active
        ctx = active()
        err = ctx.file_error(path) if ctx is not None else ''
        if err:return {"ok":False,"error":err}
        return self.pipeline.enqueue_file(path,{"title":"Torrent manuel","provider":"manual"})

    def list(self):
        try:
            xs = self.client().info();self.last_error=''
            return [{"hash": x.get("hash"), "name": x.get("name"), "progress": round(float(x.get("progress", 0)) * 100, 1),
                     "state": x.get("state"), "dlspeed": x.get("dlspeed"), "eta": x.get("eta")} for x in xs]
        except Exception as exc:
            self.last_error=redact_text(f'{type(exc).__name__}: {exc}');return []
