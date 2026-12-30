"""Minimal HTTP/1.1 server used by phone pairing on Decky's frozen runtime."""
import socket
import threading

MAX_BODY = 64 * 1024
_REASONS = {200: "OK", 400: "Bad Request", 404: "Not Found", 405: "Method Not Allowed",
            408: "Request Timeout", 413: "Payload Too Large", 422: "Unprocessable Entity",
            431: "Request Header Fields Too Large"}
_SECURITY_HEADERS = (
    ("Cache-Control", "no-store"),
    ("Referrer-Policy", "no-referrer"),
    ("X-Frame-Options", "DENY"),
    ("X-Content-Type-Options", "nosniff"),
    # img-src data: only — the CAPTCHA picture of a download link is embedded in the page; nothing is ever fetched.
    ("Content-Security-Policy", "default-src 'none'; img-src data:; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"),
)
MAX_HEADER = 16 * 1024


class _MiniHTTPServer:
    """Just enough HTTP/1.1 for one form page and one POST, using only ``socket`` and
    ``threading`` (``http.server`` is absent from Decky's frozen runtime).

    One short-lived thread per connection, ``Connection: close``, 10 s socket timeout,
    16 KiB header cap and the same 64 KiB body cap as before. The request line and the
    token are never logged."""

    def __init__(self, address, handle):
        self._handle = handle
        self._stop = threading.Event()
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind(address)
        self._sock.listen(16)
        self._sock.settimeout(0.5)
        self._slots = threading.BoundedSemaphore(8)
        self.server_address = self._sock.getsockname()

    def serve_forever(self):
        while not self._stop.is_set():
            try:
                conn, addr = self._sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            if not self._slots.acquire(blocking=False):
                try: conn.close()
                except OSError: pass
                continue
            threading.Thread(target=self._serve_guarded, args=(conn, addr), name="gamedeck-pairing-conn", daemon=True).start()

    def _serve_guarded(self, conn, addr):
        try:
            self._serve(conn, addr)
        finally:
            self._slots.release()

    def shutdown(self):
        self._stop.set()

    def server_close(self):
        self._stop.set()
        try:
            self._sock.close()
        except OSError:
            pass

    @staticmethod
    def _reply(conn, code, body, ctype, extra_headers=()):
        data = body.encode("utf-8") if isinstance(body, str) else bytes(body)
        head = [f"HTTP/1.1 {code} {_REASONS.get(code, 'OK')}", "Server: GameDeck",
                f"Content-Type: {ctype}", f"Content-Length: {len(data)}", "Connection: close"]
        head += [f"{k}: {v}" for k, v in _SECURITY_HEADERS]
        head += [f"{k}: {v}" for k, v in (extra_headers or ())]
        conn.sendall(("\r\n".join(head) + "\r\n\r\n").encode("latin-1") + data)

    def _serve(self, conn, addr):
        text = "text/plain; charset=utf-8"
        try:
            conn.settimeout(10)
            data = b""
            while b"\r\n\r\n" not in data:
                chunk = conn.recv(4096)
                if not chunk:
                    return
                data += chunk
                if len(data) > MAX_HEADER:
                    return self._reply(conn, 431, "Headers too large", text)
            head, _, rest = data.partition(b"\r\n\r\n")
            lines = head.decode("latin-1").split("\r\n")
            parts = lines[0].split(" ")
            if len(parts) != 3 or not parts[2].startswith("HTTP/"):
                return self._reply(conn, 400, "Bad request", text)
            method, target = parts[0].upper(), parts[1]
            headers = {}
            header_counts = {}
            malformed_header = False
            for line in lines[1:]:
                k, sep, v = line.partition(":")
                if not sep:
                    malformed_header = True
                    continue
                key = k.strip().lower()
                if not key:
                    malformed_header = True
                    continue
                header_counts[key] = header_counts.get(key, 0) + 1
                headers[key] = v.strip()
            if malformed_header:
                return self._reply(conn, 400, "Bad request", text)
            # This tiny server never supports request pipelining/proxies, so accepting
            # ambiguous framing only creates request-smuggling edge cases.  Reject
            # duplicate Content-Length and TE+CL instead of choosing an arbitrary value.
            if header_counts.get("content-length", 0) > 1 or (
                "transfer-encoding" in headers and "content-length" in headers
            ):
                return self._reply(conn, 400, "Ambiguous request framing", text)
            body = b""
            if method == "POST":
                if "chunked" in headers.get("transfer-encoding", "").lower():
                    body = None
                else:
                    try:
                        n = int(headers.get("content-length") or 0)
                    except ValueError:
                        n = -1
                    if n <= 0 or n > MAX_BODY:
                        body = None
                    else:
                        body = rest
                        while len(body) < n:
                            chunk = conn.recv(min(65536, n - len(body)))
                            if not chunk:
                                return
                            body += chunk
                        body = body[:n]
            result = self._handle(method, target, body, str(addr[0] or ""))
            if isinstance(result, tuple) and len(result) == 4:
                code, payload, ctype, extra_headers = result
            else:
                code, payload, ctype = result
                extra_headers = ()
            self._reply(conn, code, payload, ctype, extra_headers)
        except socket.timeout:
            try:
                self._reply(conn, 408, "Request timeout", text)
            except OSError:
                pass
        except (OSError, ValueError, UnicodeError):
            pass
        finally:
            try:
                conn.close()
            except OSError:
                pass

