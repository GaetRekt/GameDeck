"""Only the page's own site talks to the console's browser: advertising is refused before it loads.

Measured on a console (FileDitch file page): an advertising blocker that must not break the page. The page loads a script from an advertising site; the first press on its download
button then opens an advertising window instead of the download — on a console that is Steam's web browser, in front
of everything. With that one script refused, the same press starts the download. Container pages (FileCrypt) behave
alike: one sent the console's browser to a fake news page.

A second connection to the page's debugging socket holds every request before it leaves. What goes on: the page's own
site and the content network that carries its name, the few shared libraries and verification services pages are
built with, and inert content (pictures, styles, fonts). What is refused: a script or a data request to anywhere
else, and another site's page inside the page (a frame) — a file the page hands over from another site goes on, that
is the download. Nothing is run in the page and no answer is rewritten.

A window the page still opens (advertising written in the page itself) cannot be prevented this way. Measured the
same day with a harmless address: the Steam client gives such a window to its own web browser — one view, reused,
unrelated to the page that asked — and brings that browser to the front. The guard therefore closes the page that
has just appeared there on a site the page is not allowed, and asks Steam's interface to go back when it is on its
browser screen. An empty window is left alone: a page may start its download through one (measured: FileDitch).

Without risk: if this connection fails or stops, the browser lets every request through again by itself; and the
person in front of a page that needs something refused can ask for the page as it is (`ConsoleBrowser.unguard`).
"""
import json
import select
import threading
import time
import urllib.parse
import urllib.request

# Verification services and shared libraries: a page that needs a person is built with them.
# A verification is shown, never answered: a person answers it. Measured: FileCrypt's is served by cutcaptcha.net.
SHARED = ('challenges.cloudflare.com', 'hcaptcha.com', 'recaptcha.net', 'gstatic.com', 'cutcaptcha.net', 'geetest.com', 'geevisit.com',
          'arkoselabs.com', 'funcaptcha.com', 'friendlycaptcha.com', 'frcapi.com', 'mtcaptcha.com', 'keycaptcha.com', 'solvemedia.com',
          'awswaf.com', 'captcha-delivery.com', 'datadome.co', 'px-cdn.net', 'px-cloud.net', 'perimeterx.net',
          'cdnjs.cloudflare.com', 'cdn.jsdelivr.net', 'ajax.googleapis.com', 'fonts.googleapis.com', 'code.jquery.com', 'unpkg.com',
          'bootstrapcdn.com', 'fontawesome.com')
PATHS = {'www.google.com': '/recaptcha/', 'google.com': '/recaptcha/'}
INERT = ('Image', 'Stylesheet', 'Font', 'Media')
# A site's content network under a name of its own, as measured.
NETWORKS = dict.fromkeys(('fileditchfiles.me', 'fileditchfiles.st', 'itsfileditchfiles.st'), ('fileditchassets.b-cdn.net',))
_KIN = ('cdn', 'static', 'assets', 'files', 'img', 'media', 'content')
_SECOND = ('co', 'com', 'net', 'org', 'gov', 'ac', 'edu')
WATCH = ('Fetch.requestPaused', 'Page.windowOpen')


def site(host):
    """The name a site is registered under: `files.example.com` and `example.com` are one site."""
    labels = str(host or '').casefold().strip('.').split('.')
    keep = 3 if len(labels) >= 3 and len(labels[-1]) == 2 and labels[-2] in _SECOND else 2
    return '.'.join(labels[-keep:])


def _within(host, name):
    return host == name or host.endswith('.' + name)


def passes(url, kind, page_host, main_frame=False, extra=()):
    """Whether a request of the page at `page_host` goes on. `kind` is the browser's own resource type."""
    try:
        parts = urllib.parse.urlsplit(str(url or ''))
    except ValueError:
        return False
    if parts.scheme not in ('http', 'https', 'ws', 'wss'):
        return True  # data:, blob:, about: — nothing leaves the console.
    host = (parts.hostname or '').casefold()
    if (main_frame and kind == 'Document') or not page_host:
        return True  # Where the page itself goes is the person's, or the flow's, business; the relay says when it left its site.
    if site(host) == site(page_host) or kind in INERT:
        return True
    if any(_within(host, name) for name in (*SHARED, *extra)) or (host in PATHS and parts.path.startswith(PATHS[host])):
        return True
    if any(_within(host, name) for name in NETWORKS.get(site(page_host), ())):
        return True
    # The site's own name under another registration (`example.cc` for `example.co`, `examplecdn.net`): its content network.
    name = site(page_host).split('.')[0]
    return len(name) >= 5 and any(label == name or (label.startswith(name) and label[len(name):].lstrip('-') in _KIN) for label in host.split('.'))


def _is_page(headers):
    """Whether an answer is a page to show (HTML), not a file handed over."""
    kind = disposition = ''
    for row in headers if isinstance(headers, list) else []:
        name = str((row or {}).get('name') or '').casefold()
        if name == 'content-type':
            kind = str(row.get('value') or '').casefold()
        elif name == 'content-disposition':
            disposition = str(row.get('value') or '').casefold()
    return not disposition.lstrip().startswith('attachment') and (not kind or kind.startswith(('text/html', 'application/xhtml')))


def _ready(sock, seconds):
    return bool(select.select([sock.sock], [], [], seconds)[0])


def _listing(port):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(f'http://127.0.0.1:{port}/json', timeout=4) as response:
        rows = json.loads(response.read(2 * 1024 * 1024))
    return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []


def _close(port, target):
    if not target or any(ch not in '0123456789ABCDEFabcdef-' for ch in str(target)):
        return
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(f'http://127.0.0.1:{port}/json/close/{target}', timeout=4) as response:
        response.read(256)


# Asked of the Steam client's own interface, never of a page: leave its web browser screen if it is on it.
BACK = "(()=>{if(location.pathname.endsWith('/externalweb')){history.back();return 1}return 0})()"
CHASE, LOOK, SNAPSHOT = 4.0, 0.3, 3.0


class Guard:
    """Holds the requests of one browser view and lets through those `passes` accepts."""

    def __init__(self, connect, url, port, extra=(), ready=_ready, clock=time.monotonic, listing=_listing, close=_close):
        self.connect, self.url, self.port, self.extra, self.ready, self.clock = connect, url, port, tuple(extra), ready, clock
        self.listing, self.close = listing, close
        self.sock = self.thread = None
        self.main, self.page_host, self.target = '', '', ''
        self.refused, self.closed, self.returned = {}, 0, 0
        self._stop = threading.Event()
        self._pages, self._seen_at, self._until, self._looked = {}, None, 0.0, 0.0

    @property
    def active(self):
        return self.thread is not None and self.thread.is_alive()

    def start(self, target=''):
        """False when the browser does not offer this: the view then works as before, unguarded."""
        try:
            self.sock = self.connect(self.url, self.port)
            self.sock.watch = WATCH
            self.main = str((((self.sock.call('Page.getFrameTree').get('frameTree') or {}).get('frame') or {}).get('id')) or '')
            self.sock.call('Page.enable')
            self.sock.call('Fetch.enable', {'patterns': [{'urlPattern': '*', 'requestStage': 'Request'}, {'urlPattern': '*', 'resourceType': 'Document', 'requestStage': 'Response'}]})
        except (OSError, ValueError, RuntimeError, AttributeError):
            self.stop()
            return False
        self.target = str(target or '')
        self.thread = threading.Thread(target=self._run, name='gamedeck-console-guard', daemon=True)
        self.thread.start()
        return True

    def _post(self, method, params):
        self.sock.count += 1
        self.sock._send(1, json.dumps({'id': self.sock.count, 'method': method, 'params': params}).encode('utf-8'))

    def _answer(self, params):
        request = params.get('request') or {}
        url, kind = str(request.get('url') or ''), str(params.get('resourceType') or '')
        main = kind == 'Document' and str(params.get('frameId') or '') == self.main
        answered = params.get('responseStatusCode') is not None or params.get('responseErrorReason') is not None
        try:
            host = (urllib.parse.urlsplit(url).hostname or '').casefold()
        except ValueError:
            host = ''
        go = passes(url, kind, self.page_host, main, self.extra)
        if not go and kind == 'Document':
            # Another site's address asked inside the page: a download the page starts (measured: FileDitch) or an
            # advertising frame. The answer tells them apart — a file goes on, a page is never shown.
            go = not answered or (300 <= int(params.get('responseStatusCode') or 0) < 400) or (answered and not _is_page(params.get('responseHeaders')))
        if go:
            if main and host and not answered:
                self.page_host = host
            self._post('Fetch.continueRequest', {'requestId': params.get('requestId')})
            return
        if len(self.refused) < 64 or host in self.refused:
            self.refused[host] = self.refused.get(host, 0) + 1
        self._post('Fetch.failRequest', {'requestId': params.get('requestId'), 'errorReason': 'BlockedByClient'})

    def _snapshot(self):
        return {str(row.get('id') or ''): str(row.get('url') or '') for row in self.listing(self.port) if row.get('type') == 'page'}

    def _watch_windows(self, now):
        """Between two requests: keep a recent picture of the browser's pages, and after the page opened a window,
        close the advertising page that appeared and bring Steam's interface back from its browser screen."""
        try:
            if now >= self._until:
                if self._seen_at is None or now - self._seen_at >= SNAPSHOT:
                    self._pages, self._seen_at = self._snapshot(), now
                return
            if now - self._looked < LOOK:
                return
            self._looked = now
            steam = ''
            for row in self.listing(self.port):
                ident, url = str(row.get('id') or ''), str(row.get('url') or '')
                if row.get('title') == 'SharedJSContext':
                    steam = str(row.get('webSocketDebuggerUrl') or '')
                elif (row.get('type') == 'page' and ident != self.target and url.startswith(('http://', 'https://')) and self._pages.get(ident) != url
                        and not passes(url, 'Script', self.page_host, False, self.extra)):
                    self.close(self.port, ident)  # Appeared since the last look, on a site the page is not allowed: the window it opened.
                    self.closed += 1
            if steam:
                side = self.connect(steam, self.port)
                try:
                    self.returned += int(bool((side.call('Runtime.evaluate', {'returnByValue': True, 'expression': BACK}, timeout=5).get('result') or {}).get('value')))
                finally:
                    side.close()
        except (OSError, ValueError, RuntimeError, AttributeError, TypeError):
            pass  # Never the reason a request waits.

    def _handle(self, message):
        method = message.get('method')
        if method == 'Fetch.requestPaused':
            self._answer(message.get('params') or {})
        elif method == 'Page.windowOpen' and str((message.get('params') or {}).get('url') or '').startswith(('http://', 'https://')):
            self._until, self._looked = self.clock() + CHASE, 0.0

    def _run(self):
        try:
            for message in list(self.sock.events):  # What the browser said while the guard was being set up.
                self._handle(message)
            del self.sock.events[:]
            while not self._stop.is_set():
                self._watch_windows(self.clock())
                if self.ready(self.sock, 0.25):
                    self._handle(self.sock._message())
        except (OSError, ValueError, RuntimeError, AttributeError, TypeError):
            pass  # The browser view went away, or said something unexpected.
        finally:
            self._drop()  # A closed connection lets every held request through: the page never hangs on the guard.

    def _drop(self):
        sock, self.sock = self.sock, None
        if sock is not None:
            sock.close()

    def stop(self):
        self._stop.set()
        thread, self.thread = self.thread, None
        if thread is not None and thread is not threading.current_thread():
            thread.join(2.5)
        self._drop()
