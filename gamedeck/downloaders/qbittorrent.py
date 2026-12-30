import json
import threading
import urllib.error
import urllib.parse
import urllib.request
import uuid
from ..core.i18n import tr


class QBittorrentClient:
    verified_delete_observable = True
    """Small qBittorrent Web API v2 client (qBittorrent 4.x/5.x).

    The SID cookie is reused across calls; the client logs in lazily and once
    more on HTTP 401/403 (expired session) instead of on every request.
    """

    def __init__(self, base_url="http://127.0.0.1:8080", username="", password="", timeout=15):
        self.base = str(base_url or "").rstrip("/")
        self.username = username
        self.password = password
        self.timeout = timeout
        # Avoid http.cookiejar: Decky's trimmed Python runtime may omit optional
        # ``http.*`` helpers. qBittorrent only needs one SID cookie, so keep it
        # explicitly instead of making backend import depend on cookiejar.
        self._cookie = ""
        self.opener = urllib.request.build_opener()
        self._logged_in = False
        self._lock = threading.RLock()

    def _headers(self, extra=None):
        # qBittorrent's CSRF protection checks Referer/Origin against the host.
        u = urllib.parse.urlsplit(self.base)
        h = {"Referer": self.base + "/", "Origin": f"{u.scheme}://{u.netloc}", "User-Agent": "GameDeck/2.2"}
        if self._cookie:
            h["Cookie"] = self._cookie
        if extra:
            h.update(extra)
        return h

    def _capture_cookie(self, headers):
        try:
            values = headers.get_all("Set-Cookie") or []
        except Exception:
            one = headers.get("Set-Cookie") if headers else None
            values = [one] if one else []
        for raw in values:
            first = str(raw or "").split(";", 1)[0].strip()
            name = first.split("=", 1)[0] if "=" in first else ""
            if name == "SID" or name.startswith("QBT_SID"):
                self._cookie = first
                return

    def _open(self, req, timeout=None):
        with self.opener.open(req, timeout=timeout or self.timeout) as r:
            self._capture_cookie(r.headers)
            return r.read()

    def _raw_post(self, path, data, timeout=None):
        req = urllib.request.Request(self.base + path, data=urllib.parse.urlencode(data).encode(), headers=self._headers())
        return self._open(req, timeout).decode(errors="replace")

    def _request(self, fn):
        with self._lock:
            if not self._logged_in:
                self.login()
            try:
                return fn()
            except urllib.error.HTTPError as e:
                if e.code not in (401, 403):
                    raise
                self._logged_in = False
                self.login()
                return fn()

    def _post(self, path, data, timeout=None):
        return self._request(lambda: self._raw_post(path, data, timeout))

    def _get(self, path, params=None):
        url = self.base + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        return self._request(lambda: self._open(urllib.request.Request(url, headers=self._headers())))

    def login(self):
        """qBittorrent <= 5.0 answers 200 "Ok." / 200 "Fails."; 5.1+ answers 204 (empty) / 401."""
        with self._lock:
            req = urllib.request.Request(self.base + "/api/v2/auth/login",
                                         data=urllib.parse.urlencode({"username": self.username, "password": self.password}).encode(),
                                         headers=self._headers())
            try:
                with self.opener.open(req, timeout=self.timeout) as r:
                    code = r.status
                    self._capture_cookie(r.headers)
                    body = r.read().decode(errors="replace").strip()
            except urllib.error.HTTPError as e:
                if e.code == 401:
                    raise RuntimeError("qBittorrent authentication failed") from e
                if e.code == 403:
                    raise RuntimeError(tr("qBittorrent a banni cette IP après trop d'échecs de connexion", "qBittorrent banned this IP after too many failed logins")) from e
                raise
            cookie_name = self._cookie.split("=", 1)[0] if self._cookie else ""
            has_sid = cookie_name == "SID" or cookie_name.startswith("QBT_SID")
            if body == "Ok." or (code == 204 and not body) or (code == 200 and not body and has_sid):
                self._logged_in = True
                return True
            raise RuntimeError("qBittorrent authentication failed")

    def webapi_version(self):
        return self._get("/api/v2/app/webapiVersion").decode().strip()

    def download_limit(self):
        """The global download limit in bytes/s (0 = none)."""
        return int((self._get("/api/v2/transfer/downloadLimit") or b"0").decode().strip() or 0)

    def set_download_limit(self, limit):
        """The global download limit in bytes/s (0 = none), set while a game runs and given back after."""
        return self._post("/api/v2/transfer/setDownloadLimit", {"limit": max(0, int(limit))})

    def preferences(self):
        """Read current qBittorrent preferences for diagnostics/policy verification."""
        return json.loads(self._get("/api/v2/app/preferences") or b"{}")

    @staticmethod
    def _add_refused(e):
        # An invalid .torrent is answered
        # « 415 Unsupported Media Type » and surfaced as a raw HTTP error that told the user
        # to fix the qBittorrent settings. qBittorrent 5.1+ answers 409 on a refused add.
        if getattr(e, "code", 0) == 415:
            return RuntimeError(tr("qBittorrent a refusé le fichier .torrent : invalide ou corrompu", "qBittorrent refused the .torrent file: invalid or corrupt"))
        if getattr(e, "code", 0) == 409:
            return RuntimeError(tr("qBittorrent : 409 conflit — torrent déjà présent ou refusé", "qBittorrent: 409 conflict — torrent already present or refused"))
        return None

    def _add(self, fn):
        try:
            return fn()
        except urllib.error.HTTPError as e:
            mapped = self._add_refused(e)
            if mapped:
                raise mapped from e
            raise

    @staticmethod
    def _check_add(out):
        if str(out or "").strip() == "Fails.":
            raise RuntimeError(tr("qBittorrent a refusé le torrent (URI invalide ou torrent déjà présent)", "qBittorrent refused the torrent (invalid URI or torrent already present)"))
        return True

    def set_preferences(self, prefs):
        import json as _json
        return self._post("/api/v2/app/setPreferences", {"json": _json.dumps(prefs)})

    def add_url(self, uri, savepath, tags="", paused=False):
        # qBittorrent < 5 uses "paused", >= 5 uses "stopped": send both.
        flag = "true" if paused else "false"
        data = {"urls": uri, "savepath": str(savepath), "paused": flag, "stopped": flag, "autoTMM": "false"}
        if tags:
            data["tags"] = tags
        return self._check_add(self._add(lambda: self._post("/api/v2/torrents/add", data)))

    def add_magnet(self, magnet, savepath, tags=""):
        return self.add_url(magnet, savepath, tags)

    def add_torrent_bytes(self, payload, savepath, filename="download.torrent", tags="", paused=False):
        boundary = "----GameDeck" + uuid.uuid4().hex
        parts = []

        def field(name, value):
            parts.extend([f"--{boundary}\r\n".encode(), f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode(), str(value).encode(), b"\r\n"])

        field("savepath", savepath)
        field("paused", "true" if paused else "false")
        field("stopped", "true" if paused else "false")
        field("autoTMM", "false")
        if tags:
            field("tags", tags)
        safe_name = str(filename).replace('"', "_").replace("\r", "").replace("\n", "")
        parts.extend([f"--{boundary}\r\n".encode(), f'Content-Disposition: form-data; name="torrents"; filename="{safe_name}"\r\n'.encode(),
                      b"Content-Type: application/x-bittorrent\r\n\r\n", payload, b"\r\n", f"--{boundary}--\r\n".encode()])
        body = b"".join(parts)

        def send():
            req = urllib.request.Request(self.base + "/api/v2/torrents/add", data=body,
                                         headers=self._headers({"Content-Type": f"multipart/form-data; boundary={boundary}"}))
            return self._open(req, 20).decode(errors="replace")

        return self._check_add(self._add(lambda: self._request(send)))

    def info(self, hashes="", tag=""):
        params = {}
        if hashes:
            params["hashes"] = hashes
        if tag:
            params["tag"] = tag
        return json.loads(self._get("/api/v2/torrents/info", params) or b"[]")

    def files(self, torrent_hash):
        return json.loads(self._get("/api/v2/torrents/files", {"hash": torrent_hash}) or b"[]")

    def set_file_priority(self, torrent_hash, indexes, priority):
        """0 = do not download. Indexes are the positions qBittorrent lists the files at."""
        ids = "|".join(str(int(index)) for index in indexes)
        return self._post("/api/v2/torrents/filePrio", {"hash": torrent_hash, "id": ids, "priority": int(priority)}) if ids else None

    def _compat_action(self, modern, legacy, hashes):
        try:
            self._post(f"/api/v2/torrents/{modern}", {"hashes": hashes})
        except urllib.error.HTTPError as e:
            if e.code != 404:  # qBittorrent 4.x does not know stop/start
                raise
            self._post(f"/api/v2/torrents/{legacy}", {"hashes": hashes})
        return True

    def pause(self, hashes):
        return self._compat_action("stop", "pause", hashes)

    def resume(self, hashes):
        return self._compat_action("start", "resume", hashes)

    def reannounce(self, hashes):
        self._post("/api/v2/torrents/reannounce", {"hashes": hashes})
        return True

    def delete(self, hashes, delete_files=False):
        self._post("/api/v2/torrents/delete", {"hashes": hashes, "deleteFiles": "true" if delete_files else "false"})
        return True
