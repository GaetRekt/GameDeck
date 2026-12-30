"""One-shot LAN pairing: send a key/config/magnet from a phone instead of typing it.

Threat model and guarantees (home LAN, controller-only device):
- opt-in, started explicitly from the UI for ONE purpose, one session at a time;
- bound to one RFC1918 LAN address only (never 0.0.0.0; public/CGNAT addresses rejected);
- unguessable 144-bit token in the path; any other path answers 404;
- expires after ``ttl`` seconds (default 5 min) and stops after one successful submit,
  after 5 rejected values or after 30 requests with a wrong token;
- 64 KiB request cap, no-store/no-referrer/frame-deny headers;
- plain HTTP: the value crosses the LAN unencrypted. The UI says so; use it on a
  trusted network only.
"""
import html
import secrets
import threading
import time
import urllib.parse

PAGE = """<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer"><title>GameDeck</title>
<style>body{{font-family:system-ui,sans-serif;background:#0e141b;color:#e8eef5;margin:0;padding:24px;max-width:560px}}
h1{{font-size:20px}}textarea{{width:100%;min-height:140px;font:14px monospace;border-radius:8px;padding:10px;box-sizing:border-box}}
button{{margin-top:14px;width:100%;padding:14px;font-size:16px;border:0;border-radius:8px;background:#1a9fff;color:#fff}}
.m{{opacity:.7;font-size:13px}}.e{{color:#ff8080}}.ok{{color:#7dff9a}}</style></head><body>
<h1>GameDeck · {label}</h1>{message}
<form method="post"><textarea name="value" autofocus placeholder="{hint}" required></textarea>
<button type="submit">Envoyer à GameDeck</button></form>
<p class="m">Session à usage unique, expire à {expires}. Réseau local non chiffré : à utiliser à la maison uniquement.</p>
</body></html>"""

DONE = """<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GameDeck</title><style>body{font-family:system-ui,sans-serif;background:#0e141b;color:#7dff9a;padding:24px}</style></head>
<body><h1>✓ Reçu par GameDeck</h1><p style="color:#e8eef5">Cette page peut être fermée.</p></body></html>"""


from .pairing_common import RESULT_GRACE, UNREAD_WIPE, _rfc1918, lan_ip
from .redaction import redact_text
from .pairing_lifecycle import PairingLifecycleMixin
from .pairing_share import PairingShareMixin
from .pairing_portal import PairingPortalMixin



from .pairing_http import _MiniHTTPServer
from .pairing_forms import parse_form_payload, render_form



class PairingService(PairingPortalMixin, PairingShareMixin, PairingLifecycleMixin):
    def __init__(self, logs=None, portal_home=None):
        self.logs, self.portal_home = logs, portal_home  # portal: the page listed on ConsoleDeck's remote page too
        self._lock = threading.Lock()
        self._lifecycle = threading.RLock()
        self._server = None
        self._session = None

    def _log(self, level, msg):
        if self.logs:
            self.logs.add(level, msg)

    # ------------------------------------------------------------------ lifecycle
    def start(self, purpose, label, hint, apply_cb, ttl=300, bind_ip=None, form=None):
        """Serialize session replacement; concurrent double-clicks cannot orphan a port."""
        with self._lifecycle:
            return self._start(purpose, label, hint, apply_cb, ttl, bind_ip, form)

    def _start(self, purpose, label, hint, apply_cb, ttl=300, bind_ip=None, form=None):
        """``apply_cb(text) -> dict`` validates/applies the value; ok=False rejects it.

        Served by ``_MiniHTTPServer`` (plain ``socket`` + ``threading``). Decky's
        frozen PluginLoader runtime ships without ``http.server``/``socketserver``.
        """
        self.stop()
        ip = bind_ip or lan_ip()
        explicit_loopback = bool(bind_ip and str(bind_ip).startswith("127."))
        if not explicit_loopback and not _rfc1918(ip):
            raise RuntimeError("Pairing refusé : l’adresse d’écoute doit être un LAN privé RFC1918")
        token = secrets.token_urlsafe(18)
        session = {
            "id": secrets.token_hex(8), "purpose": str(purpose), "label": str(label), "hint": str(hint),
            "token": token, "expires_at": time.time() + max(30, int(ttl)), "status": "waiting",
            "error": "", "rejected": 0, "bad_requests": 0, "processing": False, "result": None,
        }
        service = self
        text = "text/plain; charset=utf-8"

        def authorized(target, client_ip):
            if not (_rfc1918(client_ip) or (explicit_loopback and client_ip.startswith("127."))):
                return False
            with service._lock:
                s = service._session
                if s is not session or s["status"] != "waiting":
                    return False
                if time.time() > s["expires_at"]:
                    s["status"] = "expired"
                    service._stop_async()
                    return False
                path = urllib.parse.urlsplit(target).path.strip("/")
                if not secrets.compare_digest(path, s["token"]):
                    s["bad_requests"] += 1
                    if s["bad_requests"] >= 30:
                        s["status"] = "error"; s["error"] = "Trop de requêtes invalides"
                        service._stop_async()
                    return False
                return True

        def page(message="", values=None):
            expires = time.strftime("%H:%M", time.localtime(session["expires_at"]))
            if form:return render_form(form,session["label"],expires,message,values)
            return PAGE.format(label=html.escape(session["label"]), hint=html.escape(session["hint"]),
                               expires=expires, message=message)

        def claim_submission():
            """Atomically reserve the one-shot submit slot.

            A valid token may be POSTed twice by a browser/retry or by two LAN clients.
            Only one callback is ever allowed to run; a stale callback from an older
            session can never stop or mutate a newer session.
            """
            with service._lock:
                cur=service._session
                if cur is not session or cur["status"] != "waiting" or cur.get("processing"):
                    return False
                if time.time() > cur["expires_at"]:
                    cur["status"]="expired";service._stop_async();return False
                cur["processing"]=True
                return True

        def handle(method, target, body, client_ip):
            """Returns (status, body, content-type). ``body`` is None for an invalid length."""
            if method not in ("GET", "POST"):
                return 405, "Method not allowed", text
            if not authorized(target, client_ip):
                return 404, "Not found", text
            if method == "GET":
                return 200, page(), "text/html; charset=utf-8"
            if body is None:
                return 413, page('<p class="e">Valeur vide ou trop volumineuse.</p>'), "text/html; charset=utf-8"
            raw = body.decode("utf-8", errors="replace")
            values=None
            if form:
                value,values,_action=parse_form_payload(form,raw)
            else:value = (urllib.parse.parse_qs(raw).get("value") or [""])[0].strip()
            if not value:
                return 400, page('<p class="e">Valeur vide.</p>',values), "text/html; charset=utf-8"
            if not claim_submission():
                return 404, "Not found", text
            try:
                res = apply_cb(value) or {}
            except Exception as e:  # never leak a traceback to the phone
                res = {"ok": False, "error": redact_text(e)}
            with service._lock:
                # The user may have cancelled/restarted pairing while apply_cb ran, or
                # the session may have expired. Never let an old callback stop the new
                # server or overwrite its state.
                if service._session is not session or session["status"] != "waiting" or not session.get("processing"):
                    return 404, "Not found", text
                session["processing"] = False
                if res.get("ok") and res.get('keep_open'):
                    session["processing"] = False;session["result"] = None
                    for name in res.get('clear') or ():(values or {}).pop(name,None)
                    message='<p class="ok">'+html.escape(str(res.get('message') or '✓ Test réussi'))+'</p>'
                    return 200,page(message,values),"text/html; charset=utf-8"
                if res.get("ok"):
                    session["status"] = "done"; session["result"] = {k: v for k, v in res.items() if k not in {"ok","keep_open","message"}}
                    service._schedule_wipe(session, UNREAD_WIPE)
                    service._stop_async()
                    return 200, DONE, "text/html; charset=utf-8"
                session["rejected"] += 1; session["error"] = redact_text(res.get("error") or "Valeur refusée")[:300]
                if session["rejected"] >= 5:
                    session["status"] = "error"; service._stop_async()
                message = f'<p class="e">{html.escape(session["error"])}</p>'
            return 422, page(message,values), "text/html; charset=utf-8"

        server = _MiniHTTPServer((ip, 0), handle)
        with self._lock:
            self._server = server
            self._session = session
        threading.Thread(target=server.serve_forever, name="gamedeck-pairing", daemon=True).start()
        threading.Thread(target=self._expire_later, args=(session,), daemon=True).start()
        port = server.server_address[1]
        self._portal_open(session, port)
        self._log("info", f"pairing {purpose} ouvert sur {ip}:{port} ({max(30,int(ttl))} s, usage unique)")
        return {"ok": True, "id": session["id"], "url": f"http://{ip}:{port}/{token}",
                "expires_at": int(session["expires_at"]), "ip": ip, "port": port}


