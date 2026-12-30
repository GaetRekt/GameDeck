"""Second HTTP client for public hoster pages that refuse Python's own.

Measured: FuckingFast answers 403 to urllib whatever the headers, and serves the same request
to curl with GameDeck's own User-Agent (page, link request and file alike). No challenge is involved and nothing
is impersonated: the request is identical, only the HTTP stack differs.
Same limits as the first client: HTTPS only, a single hop (redirects are returned, not followed), bounded body,
public address required.
"""
import re
import shutil
import subprocess
import tempfile
import weakref
from pathlib import Path

from .console_browser import browser_for, waiting_page
from .network_redirect import ensure_redirect_target
from .secure_fetch_transport import cleanup_curl_secret_files, curl_secret_config
from .i18n import tr

# Hosts whose page GameDeck may open in the console's browser: only those listed here (FuckingFast).
BROWSER_HOSTS = ('fuckingfast.co', 'fuckingfast.net')
HEADER = re.compile(r'^([A-Za-z0-9!#$%&\'*+.^_`|~-]+):[ \t]*(.*)$')


class CurlClient:
    """One cookie jar in a private temporary folder, removed with the object."""

    def __init__(self, cafile='', run=subprocess.run, which=shutil.which):
        self.cafile, self.run, self.binary = cafile, run, which('curl')
        self.folder = None

    @property
    def available(self):
        return bool(self.binary)

    def _work(self):
        if self.folder is None:
            self.folder = Path(tempfile.mkdtemp(prefix='.gamedeck-hoster-'))
            weakref.finalize(self, shutil.rmtree, str(self.folder), True)
        return self.folder

    def request(self, url, *, method='GET', headers=None, body=None, timeout=20, max_bytes=1_000_000):
        """(status, lower-cased headers, text). The body is read only for a 2xx answer, as the first client does."""
        folder = self._work()
        cfg = body_cfg = None
        out, head = folder / 'body', folder / 'head'
        try:
            cfg, body_cfg = curl_secret_config(url, headers or {}, body)
            cmd = [self.binary, '-q', '--silent', '--show-error', '--proto', '=https', '--tlsv1.2', '--connect-timeout', '8',
                   '--max-time', str(max(1, int(timeout))), '--max-filesize', str(int(max_bytes)), '--cookie', str(folder / 'jar'),
                   '--cookie-jar', str(folder / 'jar'), '--dump-header', str(head), '--output', str(out),
                   '--write-out', '%{http_code}\n%{remote_ip}', '--config', str(cfg)]
            if method == 'POST' and body is None:
                cmd += ['--request', 'POST']
            if self.cafile:
                cmd += ['--cacert', self.cafile]
            done = self.run(cmd, capture_output=True, text=True, timeout=float(timeout) + 5)
            meta = (done.stdout or '').splitlines()
            status = int(meta[0]) if meta and meta[0].strip().isdigit() else 0
            if not status:
                raise RuntimeError(tr('requête refusée par le client HTTP de secours', 'request refused by the backup HTTP client'))
            ensure_redirect_target(url, url, remote_ip=meta[1].strip() if len(meta) > 1 else '')
            headers_out = {}
            try:
                for line in head.read_text('latin-1', 'replace').splitlines():
                    match = HEADER.match(line)
                    if match:
                        headers_out[match.group(1).casefold()] = match.group(2).strip()
            except OSError:
                pass
            text = ''
            if 200 <= status < 300:
                try:
                    with open(out, 'rb') as stream:
                        text = stream.read(int(max_bytes)).decode('utf-8', 'replace')
                except OSError:
                    text = ''
            return status, headers_out, text
        except subprocess.TimeoutExpired:
            raise RuntimeError('délai dépassé') from None
        finally:
            cleanup_curl_secret_files(cfg, body_cfg)
            for path in (out, head):
                try:
                    path.unlink(missing_ok=True)
                except OSError:
                    pass


def second_request(session, status, url, method, headers, body, timeout, max_bytes, ca_bundle):
    """Hand a hoster session over to the second client, then to the console's browser if the host shows both a waiting page.

    `status` None: already handed over. Returns the reply, or None when the first client's answer stands (no curl, or a
    session built on an injected opener)."""
    sent = {**headers, **({'Content-Type': 'application/x-www-form-urlencoded'} if body is not None else {})}
    if getattr(session, 'via_browser', False):
        return session.browser.request(url, method=method, headers=sent, body=body, timeout=timeout, max_bytes=max_bytes)
    if status is not None:
        if session.curl is None and session._own_opener:
            session.curl = CurlClient(ca_bundle() or '')
        if session.curl is None or not session.curl.available:
            return None
        session.via_curl = True
    got = session.curl.request(url, method=method, headers=sent, body=body, timeout=timeout, max_bytes=max_bytes)
    if status is not None and waiting_page(got) and (session._own_opener or getattr(session, 'browser', None) is not None):
        browser = browser_for(session, BROWSER_HOSTS)
        if browser.allowed(url) is not None and browser.available:
            session.via_browser = True  # The page is then read where a person would read it; the session stays there.
            return browser.request(url, method=method, headers=sent, body=body, timeout=timeout, max_bytes=max_bytes)
    return got
