"""The console's own browser as the last HTTP client for a hoster page that answers anything else with a waiting page.

Measured on a console: FuckingFast answered `403 cf-mitigated: challenge` to Python and to curl, and
served the same page at once to the browser of the Steam client on the same machine. GameDeck opens the page in a
hidden view of that browser (nothing is drawn on screen), reads it and sends the page's own same-origin request
from it. Nothing is answered or simulated for the page: when it still shows a waiting page after a few seconds, or
leaves its host, GameDeck stops and says so — a person can then use « QR téléphone ».

Limits: loopback debugging socket of the Steam client only (the one Decky itself uses), HTTPS pages of the hosts the
caller names, same-origin requests, a fixed set of request headers, bounded answers, one view at a time, removed
after use and by a timer, hidden and closed to input. No Referer or User-Agent is set: the browser sends its own.
"""
import base64
import json
import os
import re
import secrets
import socket
import struct
import threading
import time
import urllib.parse
import urllib.request
from .i18n import tr

PORT = 8080
STORE = '__gamedeckHosterViews'
WAITING = re.compile(r'just a moment|attention required|un instant', re.I)
SENT = ('accept', 'content-type', 'hx-request', 'hx-current-url')
SETTLE, LIFETIME, HUMAN_LIFETIME, MAX_FRAME = 12.0, 90.0, 900.0, 4 * 1024 * 1024
BLOCKED = 'page d’attente anti-robot (CAPTCHA) — utiliser « QR téléphone » sur cette méthode'
_LOCK = threading.Lock()
_OPEN = []


class DebugSocket:
    """Minimal WebSocket client for the loopback debugging socket: text frames in, masked text frames out."""

    def __init__(self, url, port=PORT, timeout=10):
        prefix = f'ws://127.0.0.1:{port}/'
        url = str(url or '').replace('ws://localhost:', 'ws://127.0.0.1:', 1)
        if not url.startswith(prefix + 'devtools/') or any(ch in url for ch in '\r\n '):
            raise ValueError(tr('adresse de débogage refusée', 'debugging address refused'))
        self.sock = socket.create_connection(('127.0.0.1', port), timeout=timeout)
        key = base64.b64encode(os.urandom(16)).decode('ascii')
        self.sock.sendall((f'GET /{url[len(prefix):]} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\n'
                           f'Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n').encode('ascii'))
        head = b''
        while b'\r\n\r\n' not in head and len(head) < 8192:
            head += self._read(1)
        if b' 101 ' not in head.split(b'\r\n', 1)[0]:
            self.close()
            raise ConnectionError(tr('socket de débogage indisponible', 'debugging socket unavailable'))
        self.count, self.watch, self.events = 0, (), []  # `watch`: names of page events kept for the caller (a download that begins).

    def _read(self, size):
        data = b''
        while len(data) < size:
            chunk = self.sock.recv(size - len(data))
            if not chunk:
                raise ConnectionError(tr('socket de débogage fermé', 'debugging socket closed'))
            data += chunk
        return data

    def _send(self, opcode, payload):
        size, mask = len(payload), os.urandom(4)
        head = bytes([0x80 | opcode]) + (bytes([0x80 | size]) if size < 126 else b'\xfe' + struct.pack('>H', size) if size < 65536 else b'\xff' + struct.pack('>Q', size))
        self.sock.sendall(head + mask + bytes(byte ^ mask[i % 4] for i, byte in enumerate(payload)))

    def _message(self):
        text = b''
        while True:
            first, second = self._read(2)
            size = second & 0x7f
            if size == 126:
                size = struct.unpack('>H', self._read(2))[0]
            elif size == 127:
                size = struct.unpack('>Q', self._read(8))[0]
            if size > MAX_FRAME or len(text) + size > MAX_FRAME:
                raise ConnectionError(tr('réponse de débogage trop volumineuse', 'debugging answer too large'))
            data = self._read(size)
            opcode = first & 0x0f
            if opcode == 8:
                raise ConnectionError(tr('socket de débogage fermé', 'debugging socket closed'))
            if opcode == 9:
                self._send(10, data)
            elif opcode in (0, 1):
                text += data
                if first & 0x80:
                    return json.loads(text)

    def call(self, method, params=None, timeout=20):
        self.count += 1
        self.sock.settimeout(timeout)
        self._send(1, json.dumps({'id': self.count, 'method': method, 'params': params or {}}).encode('utf-8'))
        while True:
            got = self._message()
            if got.get('method') in self.watch and len(self.events) < 32:
                self.events.append(got)
            if got.get('id') == self.count:  # Other events of the page carry no id and are not GameDeck's business.
                if 'error' in got:  # Which command, and the browser's own reason, short
                    reason = str((got.get('error') or {}).get('message') or '')[:80] if isinstance(got.get('error'), dict) else ''
                    raise RuntimeError(tr(f'commande de débogage refusée ({method}{" : " + reason if reason else ""})', f'debugging command refused ({method}{" : " + reason if reason else ""})'))
                return got.get('result') or {}

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass


def _listing(port=PORT):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(f'http://127.0.0.1:{port}/json', timeout=4) as response:
        rows = json.loads(response.read(2 * 1024 * 1024))
    return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []


def _value(result):
    """The value of a Runtime.evaluate answer; a page-side exception is an error, never a value."""
    if result.get('exceptionDetails'):
        raise RuntimeError(tr('la page a refusé la demande', 'the page refused the request'))
    return (result.get('result') or {}).get('value')


class ConsoleBrowser:
    def __init__(self, hosts, port=PORT, connect=DebugSocket, listing=_listing, clock=time.monotonic, sleep=time.sleep, timer=threading.Timer, guard=None):
        """`guard`: None, or the other hosts the page needs — every other site's scripts, frames and data requests are
        then refused (see console_guard): advertising never loads."""
        self.hosts = tuple(host.casefold() for host in hosts)
        self.port, self.connect, self.listing, self.clock, self.sleep, self.timer = port, connect, listing, clock, sleep, timer
        self.key = self.steam = self.view = self.page = self.pending = self.guard = None
        self.guard_hosts = guard
        self.target_id = ''

    def _steam_target(self):
        return next((row for row in self.listing(self.port) if row.get('title') == 'SharedJSContext' and row.get('webSocketDebuggerUrl')), None)

    @property
    def available(self):
        try:
            return self._steam_target() is not None
        except (OSError, ValueError):
            return False

    def allowed(self, url):
        try:
            parts = urllib.parse.urlsplit(str(url or ''))
        except ValueError:
            return None
        host = (parts.hostname or '').casefold().removeprefix('www.')
        if parts.scheme != 'https' or host not in self.hosts or parts.username is not None or parts.port not in (None, 443):
            return None
        return parts

    def _open(self, url, timeout, size=(1024, 768), human=False, back=False, via='', touch=False):
        """`human`: a person will look at the page and act on it — a waiting page is theirs to pass, and the page may move on.

        `back`: a hoster that only serves visitors of the site it is linked from sends anyone else to that site
        (measured: Buzzheavier to the source's own site). The page is then asked once more from that site, as a visitor
        following the link there would. Only for the hosters listed here.

        `via`: the same for a hoster that shows an error instead of sending there (measured: MegaDB): the caller names
        the site the file is published on; it is opened first and the page is asked from it.

        `touch`: the flow will press the page's own button (see `press`), so the view is not closed to input."""
        self.close()
        target = self._steam_target()
        if target is None:
            raise RuntimeError(tr('navigateur de la console indisponible', 'console browser unavailable'))
        self.key = 'v' + secrets.token_hex(8)
        marker = 'about:blank#' + self.key
        self.steam = self.connect(target['webSocketDebuggerUrl'], self.port)
        # Views left by an interrupted run are removed first — each after twice its own lifetime, so that a transfer
        # resolving a link never removes the page a person has been answering for a few minutes. The new one is
        # hidden before it loads anything.
        lifetime = HUMAN_LIFETIME if human else LIFETIME
        # Closed to input, except when a person operates it: measured on a console, the block also swallows the press of a replayed click.
        _value(self.steam.call('Runtime.evaluate', {'returnByValue': True, 'expression': (
            '(()=>{const s=window.%s=window.%s||{};for(const k of Object.keys(s)){if(Date.now()-s[k].at>(s[k].ttl||%d)){try{SteamClient.BrowserView.Destroy(s[k].view)}catch(e){}delete s[k]}}'
            'const v=SteamClient.BrowserView.Create({});v.SetVisible(false);try{v.SetBlockInput(%s)}catch(e){}v.SetBounds(0,0,%d,%d);s[%s]={view:v,at:Date.now(),ttl:%d};v.LoadURL(%s);return 1})()'
        ) % (STORE, STORE, int(LIFETIME * 2000), 'false' if human or touch else 'true', int(size[0]), int(size[1]), json.dumps(self.key), int(lifetime * 2000), json.dumps(marker))}))
        self.pending = self.timer(lifetime, self.close)
        self.pending.daemon = True
        self.pending.start()
        deadline = self.clock() + 8
        found = None
        while found is None and self.clock() < deadline:
            found = next((row for row in self.listing(self.port) if str(row.get('url') or '').endswith('#' + self.key) and row.get('webSocketDebuggerUrl')), None)
            if found is None:
                self.sleep(0.25)
        if found is None:
            raise RuntimeError(tr('vue du navigateur introuvable', 'browser view not found'))
        self.target_id = str(found.get('id') or '')
        self.view = self.connect(found['webSocketDebuggerUrl'], self.port)
        if self.guard_hosts is not None:
            from .console_guard import Guard
            self.guard = Guard(self.connect, found['webSocketDebuggerUrl'], self.port, self.guard_hosts)
            if not self.guard.start(self.target_id):
                self.guard = None  # A browser without this keeps working as before.
        if via:
            if not str(via).startswith('https://'):
                raise RuntimeError(tr('site de provenance refusé', 'originating site refused'))
            self.view.call('Page.navigate', {'url': via})
            deadline = self.clock() + min(SETTLE, max(4.0, timeout))
            while self.clock() < deadline:
                state = json.loads(_value(self.view.call('Runtime.evaluate', {'returnByValue': True, 'expression': 'JSON.stringify([document.title,document.readyState,location.href])'})) or '["","",""]')
                if state[1] == 'complete' and state[2].startswith('https://') and not WAITING.search(state[0]):
                    break
                self.sleep(0.5)
            else:
                raise RuntimeError(tr('site de provenance inaccessible', 'originating site unreachable'))
            _value(self.view.call('Runtime.evaluate', {'returnByValue': True, 'expression': 'location.assign(%s)' % json.dumps(url)}))
            self.sleep(0.5)
        else:
            self.view.call('Page.navigate', {'url': url})
        deadline = self.clock() + min(SETTLE, max(4.0, timeout))
        while True:
            state = json.loads(_value(self.view.call('Runtime.evaluate', {'returnByValue': True, 'expression': 'JSON.stringify([document.title,document.readyState,location.href])'})) or '["","",""]')
            here = self.allowed(state[2])
            if state[1] == 'complete' and state[2] not in ('', 'about:blank') and not state[2].startswith('about:blank#'):
                if here is None and back and state[2].startswith('https://'):
                    back = False  # Once: from the site the hoster sent us to, back to the page.
                    _value(self.view.call('Runtime.evaluate', {'returnByValue': True, 'expression': 'location.assign(%s)' % json.dumps(url)}))
                    deadline = self.clock() + min(SETTLE, max(4.0, timeout))
                    self.sleep(0.5)
                    continue
                if human:
                    # A person's page is shown wherever it went (Buzzheavier sent the
                    # phone to SteamRIP's own page, as it does any visitor not coming from there; with `back` it is now
                    # asked again from that site first, as the transfer does).
                    self.page = here or urllib.parse.urlsplit(state[2])
                    return
                if here is None:
                    raise RuntimeError(tr('la page a quitté son hébergeur', 'the page left its host'))
                if not WAITING.search(state[0]):
                    self.page = here
                    return
            if self.clock() >= deadline:
                if human and self.view is not None:
                    self.page = here or urllib.parse.urlsplit(state[2])
                    return  # Still loading: the person sees it as it is.
                raise RuntimeError(tr(BLOCKED, 'anti-bot waiting page (CAPTCHA) — use “Phone QR” on this method'))
            self.sleep(0.5)

    def request(self, url, *, method='GET', headers=None, body=None, timeout=20, max_bytes=1_000_000, back=False, via='', touch=False):
        """(status, lower-cased headers, text), like the other clients. The first GET opens the page itself."""
        wanted = self.allowed(url)
        if wanted is None or method not in ('GET', 'POST'):
            raise RuntimeError(tr('demande refusée pour le navigateur de la console', 'request refused for the console browser'))
        limit = max(1, min(int(max_bytes), 2_000_000))
        try:
            if self.view is None:
                if method != 'GET' or body is not None:
                    raise RuntimeError(tr('page à ouvrir avant toute demande', 'the page must be opened before any request'))
                self._open(urllib.parse.urlunsplit(wanted._replace(fragment='')), timeout, back=back, via=via, touch=touch)
                return 200, {}, self.read_again(3, limit=limit)
            if (wanted.scheme, wanted.hostname, wanted.port) != (self.page.scheme, self.page.hostname, self.page.port):
                raise RuntimeError(tr('demande hors de la page ouverte refusée', 'request outside the open page refused'))
            sent = {key: str(value) for key, value in (headers or {}).items() if key.casefold() in SENT}
            options = {'method': method, 'headers': sent, 'credentials': 'same-origin', 'redirect': 'follow'}
            if method == 'POST':
                options['body'] = (body or b'').decode('ascii')
            answer = _value(self.view.call('Runtime.evaluate', {'returnByValue': True, 'awaitPromise': True, 'expression': (
                '(async()=>{const r=await fetch(%s,%s);const c=r.headers.get("content-type")||"";'
                # Only a text answer is read: a request that turns out to be the file itself is dropped at once.
                'let t="";if(r.ok&&/^(text\\/|application\\/(json|xhtml))/i.test(c)){t=(await r.text()).slice(0,%d)}else{try{await r.body.cancel()}catch(e){}}'
                'return JSON.stringify({status:r.status,headers:Object.fromEntries(r.headers),text:t})})()'
            ) % (json.dumps(urllib.parse.urlunsplit(wanted._replace(fragment=''))), json.dumps(options), limit)}, timeout=max(5, min(float(timeout), 40))))
            doc = json.loads(answer or '{}')
            return int(doc.get('status') or 0), {str(k).casefold(): str(v) for k, v in (doc.get('headers') or {}).items()}, str(doc.get('text') or '')
        except (OSError, ValueError, KeyError, TypeError) as exc:
            self.close()
            raise RuntimeError(tr('navigateur de la console indisponible', 'console browser unavailable')) from exc
        except RuntimeError:
            self.close()
            raise

    def read_again(self, timeout=8, until='', limit=1_000_000):
        """The text of the open page once it has settled — and, with `until`, once it holds that mark.

        Measured on a console: a FileDitch page reached from the publishing site is complete, then loads
        itself a second time; reading it in between fails, and its button is only in the second load."""
        deadline, text, mark = self.clock() + max(0.5, min(float(timeout), 30.0)), '', str(until or '').casefold()
        expression = f'document.readyState==="complete"?document.documentElement.outerHTML.slice(0,{max(1, min(int(limit), 2_000_000))}):""'
        while self.view is not None:
            try:
                answer = self.view.call('Runtime.evaluate', {'returnByValue': True, 'expression': expression})
                text = '' if answer.get('exceptionDetails') else str((answer.get('result') or {}).get('value') or '')
            except RuntimeError:
                text = ''  # The page is on its way to its next load.
            if (text and (not mark or mark in text.casefold())) or self.clock() >= deadline:
                break
            self.sleep(0.5)
        return text

    def download_address(self, url, timeout=20):
        """Follow, from the open page, the link its own download button follows; (address, file name) of the download
        the browser then begins. The download itself is refused: GameDeck's downloader fetches the file."""
        wanted = self.allowed(url)
        if self.view is None or wanted is None or (wanted.scheme, wanted.hostname, wanted.port) != (self.page.scheme, self.page.hostname, self.page.port):
            raise RuntimeError(tr('demande hors de la page ouverte refusée', 'request outside the open page refused'))
        try:
            self.view.watch = ('Page.downloadWillBegin',)
            del self.view.events[:]  # Only a download that begins from here on.
            self.view.call('Page.enable')
            self.view.call('Page.setDownloadBehavior', {'behavior': 'deny'})
            _value(self.view.call('Runtime.evaluate', {'returnByValue': True, 'expression': 'location.assign(%s)' % json.dumps(urllib.parse.urlunsplit(wanted))}))
            deadline = self.clock() + max(3.0, min(float(timeout), 40.0))
            while self.clock() < deadline:
                for event in self.view.events:
                    params = event.get('params') or {}
                    if str(params.get('url') or '').startswith('https://'):
                        return str(params['url'])[:4096], str(params.get('suggestedFilename') or '')[:255]
                del self.view.events[:]
                self.sleep(0.5)
                self.view.call('Runtime.evaluate', {'returnByValue': True, 'expression': '1'})  # Lets pending page events through.
        except (OSError, ValueError, KeyError, TypeError) as exc:
            self.close()
            raise RuntimeError(tr('navigateur de la console indisponible', 'console browser unavailable')) from exc
        raise RuntimeError(tr('aucun téléchargement n’a démarré', 'no download started'))

    def press(self, selector, timeout=20):
        """Press the page's own download button, once, where it is on the page; (address, file name) of the download
        the browser then begins. The download itself is refused: GameDeck's downloader fetches the file."""
        if self.view is None or not re.fullmatch(r'[a-z][a-z0-9.#_-]{0,60}', str(selector or '')):
            raise RuntimeError(tr('demande hors de la page ouverte refusée', 'request outside the open page refused'))
        try:
            self.view.watch = ('Page.downloadWillBegin',)
            del self.view.events[:]
            self.view.call('Page.enable')
            self.view.call('Page.setDownloadBehavior', {'behavior': 'deny'})
            spot = json.loads(_value(self.view.call('Runtime.evaluate', {'returnByValue': True, 'expression': (
                # « download button not found » with the button in
                # the page — it is now brought into the view first, and of several alike the first one shown is pressed.
                '(()=>{for(const el of document.querySelectorAll(%s)){try{el.scrollIntoView({block:"center",inline:"center"})}catch(e){}'
                'const r=el.getBoundingClientRect();if(r.width>4&&r.height>4&&r.left>=0&&r.top>=0&&r.right<=innerWidth&&r.bottom<=innerHeight)'
                'return JSON.stringify([r.left+r.width/2,r.top+r.height/2])}return "null"})()'
            ) % json.dumps(selector)})) or 'null')
            if not spot:
                raise RuntimeError(tr('bouton de téléchargement introuvable dans la page', 'download button not found in the page'))
            for kind in ('mouseMoved', 'mousePressed', 'mouseReleased'):
                self.view.call('Input.dispatchMouseEvent', {'type': kind, 'x': float(spot[0]), 'y': float(spot[1]), 'button': 'none' if kind == 'mouseMoved' else 'left', 'clickCount': 0 if kind == 'mouseMoved' else 1})
            deadline = self.clock() + max(3.0, min(float(timeout), 40.0))
            while self.clock() < deadline:
                for event in self.view.events:
                    params = event.get('params') or {}
                    if str(params.get('url') or '').startswith('https://'):
                        return str(params['url'])[:4096], str(params.get('suggestedFilename') or '')[:255]
                del self.view.events[:]
                self.sleep(0.5)
                self.view.call('Runtime.evaluate', {'returnByValue': True, 'expression': '1'})  # Lets pending page events through.
        except (OSError, ValueError, KeyError, TypeError) as exc:
            self.close()
            raise RuntimeError(tr('navigateur de la console indisponible', 'console browser unavailable')) from exc
        raise RuntimeError(tr('aucun téléchargement n’a démarré', 'no download started'))

    def unguard(self):
        """Let the page ask every site again (a person asked for the page as it is). True when something changed."""
        guard, self.guard = self.guard, None
        if guard is None:
            return False
        guard.stop()
        return True

    def close(self):
        self.unguard()
        pending, steam, view, key = self.pending, self.steam, self.view, self.key
        self.pending = self.steam = self.view = self.page = self.key = None
        if pending is not None:
            pending.cancel()
        if steam is not None and key:
            try:
                steam.call('Runtime.evaluate', {'returnByValue': True, 'expression': (
                    '(()=>{const s=window.%s||{};const e=s[%s];if(e){try{SteamClient.BrowserView.Destroy(e.view)}catch(x){}delete s[%s]}return 1})()'
                ) % (STORE, json.dumps(key), json.dumps(key))}, timeout=5)
            except (OSError, ValueError, RuntimeError):
                pass
        for sock in (view, steam):
            if sock is not None:
                sock.close()


def waiting_page(answer):
    """A (status, headers, text) answer that is the host's waiting page for non-browsers."""
    return bool(answer) and answer[0] in (403, 503) and str(answer[1].get('cf-mitigated') or '').casefold() == 'challenge'


def browser_for(session, hosts):
    """The session's console browser, created on first need and remembered so that it can be closed after the flow."""
    browser = getattr(session, 'browser', None)
    if browser is None:
        browser = session.browser = ConsoleBrowser(hosts)
        with _LOCK:
            _OPEN.append((threading.get_ident(), browser))
    return browser


def close_views():
    """Remove the views opened by the flow that has just ended in this thread; another transfer's flow keeps its own."""
    me = threading.get_ident()
    with _LOCK:
        mine = [browser for owner, browser in _OPEN if owner == me]
        _OPEN[:] = [row for row in _OPEN if row[0] != me]
    for browser in mine:
        browser.close()
