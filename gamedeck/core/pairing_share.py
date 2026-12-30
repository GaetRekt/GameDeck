"""Read-only one-shot LAN sharing used for redacted diagnostics."""
import html
import secrets
import threading
import time
import urllib.parse

from .pairing_common import _rfc1918, lan_ip
from .pairing_http import _MiniHTTPServer


class PairingShareMixin:
    def start_share(self, label, filename, payload, ttl=300, bind_ip=None, content_type="application/zip"):
        with self._lifecycle:
            self.stop()
            ip = bind_ip or lan_ip()
            explicit_loopback = bool(bind_ip and str(bind_ip).startswith("127."))
            if not explicit_loopback and not _rfc1918(ip):
                raise RuntimeError("Partage refusé : l’adresse d’écoute doit être un LAN privé RFC1918")
            data = bytes(payload or b"")
            if not data or len(data) > 32 * 1024 * 1024:
                raise RuntimeError("Diagnostic vide ou trop volumineux")
            safe_name = ''.join(c if c.isalnum() or c in '._-' else '-' for c in str(filename or 'diagnostic.zip'))[:120] or 'diagnostic.zip'
            token = secrets.token_urlsafe(18)
            session = {
                "id": secrets.token_hex(8), "purpose": "diagnostic-share", "label": str(label),
                "token": token, "expires_at": time.time() + max(30, int(ttl)), "status": "waiting",
                "error": "", "rejected": 0, "bad_requests": 0, "processing": False,
                "result": None, "downloads": 0,
            }
            service = self
            text = "text/plain; charset=utf-8"

            def allowed(client_ip):
                return _rfc1918(client_ip) or (explicit_loopback and client_ip.startswith("127."))

            def check(target, client_ip):
                if not allowed(client_ip):
                    return None
                with service._lock:
                    current = service._session
                    if current is not session or current.get("status") != "waiting":
                        return None
                    if time.time() > current["expires_at"]:
                        current["status"] = "expired"
                        service._stop_async()
                        return None
                    path = urllib.parse.urlsplit(target).path.strip('/')
                    base = current['token']
                    if path not in {base, base + '/download'}:
                        current['bad_requests'] += 1
                        if current['bad_requests'] >= 30:
                            current['status'] = 'error'
                            current['error'] = 'Trop de requêtes invalides'
                            service._stop_async()
                        return None
                    return path

            def handle(method, target, body, client_ip):
                if method != 'GET':
                    return 405, 'Method not allowed', text
                path = check(target, client_ip)
                if not path:
                    return 404, 'Not found', text
                if path.endswith('/download'):
                    with service._lock:
                        if service._session is session:
                            session['downloads'] = int(session.get('downloads') or 0) + 1
                    return 200, data, content_type, (("Content-Disposition", f'attachment; filename="{safe_name}"'),)
                expires = time.strftime('%H:%M', time.localtime(session['expires_at']))
                page = ("<!doctype html><html lang='fr'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
                        "<meta name='referrer' content='no-referrer'><title>GameDeck diagnostic</title><style>body{font-family:system-ui;background:#0e141b;color:#e8eef5;padding:24px;max-width:560px}"
                        "a{display:block;background:#1a9fff;color:#fff;text-decoration:none;padding:16px;border-radius:9px;text-align:center;font-weight:700}.m{opacity:.7;font-size:13px}</style></head><body>"
                        f"<h1>{html.escape(str(label))}</h1><p>Diagnostic et journaux GameDeck expurgés des secrets.</p>"
                        f"<a href='/{token}/download'>Télécharger {html.escape(safe_name)}</a>"
                        f"<p class='m'>Expire à {expires}. Réseau local non chiffré : lien à utiliser à la maison uniquement.</p></body></html>")
                return 200, page, "text/html; charset=utf-8"

            server = _MiniHTTPServer((ip, 0), handle)
            with self._lock:
                self._server = server
                self._session = session
            threading.Thread(target=server.serve_forever, name='gamedeck-diagnostic-share', daemon=True).start()
            threading.Thread(target=self._expire_later, args=(session,), daemon=True).start()
            port = server.server_address[1]
            self._portal_open(session, port)
            self._log('info', f'diagnostic partageable ouvert sur {ip}:{port} ({max(30,int(ttl))} s)')
            return {"ok": True, "id": session['id'], "url": f"http://{ip}:{port}/{token}",
                    "expires_at": int(session['expires_at']), "ip": ip, "port": port, "filename": safe_name}
