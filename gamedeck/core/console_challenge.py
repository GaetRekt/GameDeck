"""A hoster page that needs a person, shown from the console's own browser and operated from the phone.

The page is
opened in a hidden view of the Steam client's browser; its picture goes to the phone page, each touch of the picture
is replayed at the same place in the view, and when the page starts a download GameDeck refuses the download itself
and keeps its address: that is the direct link, taken without any copy and paste. Measured on a console:
a hidden view can be pictured (VikingFile page with its « Vérifiez que vous êtes humain » box) and a download begun in
it is announced with its address and cancelled.

GameDeck answers nothing: it shows what the page shows and repeats what the person does. Same calls as the
GameSourceHub human session, so the same phone page drives both. Limits: HTTPS pages only, one view, removed when the
QR session ends; windows a page opens on a touch are closed; nothing the page downloads is kept.
"""
import secrets
import time
import urllib.parse

from .console_browser import PORT, ConsoleBrowser
from .i18n import tr

SIZE = (480, 800)  # A phone-shaped view: pages lay themselves out for it and the picture fits the phone unscaled.
WATCH = ('Page.downloadWillBegin',)
MAX_PICTURE = 2 * 1024 * 1024
INTRO = ('La page de l’hébergeur est ouverte sur la console. Toucher « Afficher la page », puis toucher l’image comme la page elle-même : '
         'cocher la vérification, attendre, toucher le bouton de téléchargement. Dès que le téléchargement démarre, GameDeck prend le lien — rien à copier.')


def _error(code, status=409):
    from ..providers.gsh_human_challenge import HumanChallengeError
    return HumanChallengeError(code, status)


def page_steps(groups, access=None):
    """[(file name, {'url': first page, 'pages': every page of that file}, None)] for the files of a method, or [] when
    one of them has no https page. The other pages are the same file at the release's other hosters.

    `access`: {page: the password the source publishes for it} — kept with the pages it belongs to."""
    steps = []
    for name, pages in groups:
        usable = [url for url in pages if isinstance(url, str) and url.startswith('https://')]
        if not usable:
            return []
        known = {url: access[url] for url in usable if url in (access or {})}
        steps.append((name, {'url': usable[0], 'pages': usable, **({'access': known} if known else {})}, None))
    return steps


class ConsoleChallengeClient:
    """start / frame / input / resume / cancel, as the phone relay expects them."""

    scrolls = True  # Pages are often taller than the picture: the relay offers « Monter » / « Descendre ».
    types = True    # A container may ask for its password (measured: FileCrypt): what the person writes on the phone is written in the page.

    def __init__(self, browser=None, sleep=time.sleep, port=PORT):
        self.browser_factory = browser or (lambda host: ConsoleBrowser((host,), port=port, guard=()))  # Advertising refused: see console_guard.
        self.sleep = sleep
        self.browser = self.link = None
        self.frame_id, self.size = '', SIZE

    @property
    def active(self):
        return self.browser is not None and self.browser.view is not None

    @property
    def filtered(self):
        """Advertising is being refused for this page: the relay offers the page as it is."""
        return self.active and getattr(getattr(self.browser, 'guard', None), 'active', False) is True

    def start(self, published):
        url = published.get('url') if isinstance(published, dict) else None
        try:
            parts = urllib.parse.urlsplit(str(url or ''))
        except ValueError:
            parts = None
        if not parts or parts.scheme != 'https' or not parts.hostname or parts.username is not None:
            raise _error('human_source_unsupported', 422)
        self.cancel()
        self.link = None
        self.browser = self.browser_factory(parts.hostname.casefold().removeprefix('www.'))
        if not self.browser.available:
            self.browser = None
            raise _error('human_widget_unsupported', 422)  # No console browser: the phone page carries on with the links by hand.
        try:
            self.browser._open(urllib.parse.urlunsplit(parts._replace(fragment='')), 20, size=self.size, human=True, back=sends_back(parts.hostname))
            view = self.browser.view
            view.watch = WATCH
            view.call('Page.enable')
            view.call('Page.setDownloadBehavior', {'behavior': 'deny'})
        except (OSError, ValueError, RuntimeError):
            self.cancel()
            raise _error('human_widget_unsupported', 422) from None
        return {'state': 'awaiting_first_frame'}

    def _view(self):
        if not self.active:
            raise _error('human_session_not_found', 404)
        return self.browser.view

    def _taken(self):
        """The address of a download the page began (refused by GameDeck), once."""
        for event in self.browser.view.events:
            params = event.get('params') or {}
            url = str(params.get('url') or '')
            if url.startswith('https://') and len(url) <= 4096:
                self.link = (url, str(params.get('suggestedFilename') or '')[:255])
        del self.browser.view.events[:]
        return self.link

    def _close_opened(self):
        """A touch may make the page open another window (advertising): it is closed, the page itself is kept.

        Only a window the browser says this very view opened: never one of the Steam client's own, never the user's."""
        view, mine = self.browser.view, str(getattr(self.browser, 'target_id', '') or '')
        if not mine:
            return
        try:
            infos = view.call('Target.getTargets').get('targetInfos') or []
            for info in infos[:64]:
                # An empty window is left to the page: it may start its download through one (measured: FileDitch).
                if isinstance(info, dict) and info.get('openerId') == mine and info.get('type') == 'page' and info.get('targetId') != mine and str(info.get('url') or '').startswith(('http://', 'https://')):
                    view.call('Target.closeTarget', {'targetId': str(info.get('targetId'))})
        except (OSError, ValueError, RuntimeError):
            pass  # A browser that does not answer this is left alone.

    def frame(self):
        view = self._view()
        try:
            shot = view.call('Page.captureScreenshot', {'format': 'png'}, timeout=20)
        except (OSError, ValueError, RuntimeError):
            self.cancel()
            raise _error('human_session_not_found', 404) from None
        if self._taken():
            return {'state': 'continuation_available'}
        data = shot.get('data') if isinstance(shot, dict) else None
        if not isinstance(data, str) or not data or len(data) > MAX_PICTURE:
            raise _error('human_frame_budget', 422)
        self.frame_id = secrets.token_urlsafe(18)
        return {'state': 'interaction_required', 'frameId': self.frame_id, 'imageBase64': data, 'mediaType': 'image/png',
                'width': self.size[0], 'height': self.size[1], 'host': self._host(view)}

    @staticmethod
    def _host(view):
        """Where the page is now, read from the browser's own history — nothing is run in the page. A link can send the
        browser somewhere else than the hoster (advertising), and the person must know."""
        try:
            history = view.call('Page.getNavigationHistory')
            entries = history.get('entries') or []
            entry = entries[history.get('currentIndex')] if type(history.get('currentIndex')) is int and 0 <= history['currentIndex'] < len(entries) else {}
            return (urllib.parse.urlsplit(str(entry.get('url') or '')).hostname or '')[:120]
        except (OSError, ValueError, RuntimeError, AttributeError, TypeError):
            return ''

    def _point(self, x, y):
        if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= 1 for v in (x, y)):
            raise _error('human_pointer_outside_widget', 400)
        return round(x * (self.size[0] - 1)), round(y * (self.size[1] - 1))

    def _mouse(self, kind, point, pressed=False):
        self._view().call('Input.dispatchMouseEvent', {'type': kind, 'x': point[0], 'y': point[1], 'button': 'none' if kind == 'mouseMoved' and not pressed else 'left',
                                                       'buttons': 1 if pressed or kind == 'mousePressed' else 0, 'clickCount': 0 if kind == 'mouseMoved' else 1})

    def input(self, action):
        if not isinstance(action, dict) or not self.frame_id or action.get('frameId') != self.frame_id:
            raise _error('human_frame_stale')
        self.frame_id = ''
        try:
            if action.get('action') == 'click':
                point = self._point(action.get('x'), action.get('y'))
                self._mouse('mouseMoved', point)
                self._mouse('mousePressed', point)
                self._mouse('mouseReleased', point)
            elif action.get('action') == 'drag':
                points = action.get('points')
                if not isinstance(points, list) or not 2 <= len(points) <= 24 or any(not isinstance(p, list) or len(p) != 2 for p in points):
                    raise _error('invalid_human_drag', 400)
                path = [self._point(p[0], p[1]) for p in points]
                self._mouse('mouseMoved', path[0])
                self._mouse('mousePressed', path[0])
                for point in path[1:]:
                    self._mouse('mouseMoved', point, pressed=True)
                self._mouse('mouseReleased', path[-1])
            elif action.get('action') == 'scroll':  # Measured on a console: a game page whose download button is below the picture.
                turn = action.get('dy')
                if turn not in (1, -1):
                    raise _error('invalid_human_action', 400)
                self._view().call('Input.dispatchMouseEvent', {'type': 'mouseWheel', 'x': self.size[0] // 2, 'y': self.size[1] // 2,
                                                               'deltaX': 0, 'deltaY': turn * int(self.size[1] * 0.7)})
            elif action.get('action') == 'text':  # Written where the person last touched; GameDeck writes nothing of its own.
                text = action.get('text')
                if not isinstance(text, str) or not 1 <= len(text) <= 256 or any(ord(ch) < 32 or ord(ch) == 127 for ch in text):
                    raise _error('invalid_human_action', 400)
                self._view().call('Input.insertText', {'text': text})
            elif action.get('action') == 'plain':  # The person asks for the page as it is: nothing is refused any more, and it is loaded again.
                if self.browser.unguard():
                    self._view().call('Page.reload')
                    self.sleep(2.0)
            else:
                raise _error('invalid_human_action', 400)
        except (OSError, ValueError, RuntimeError) as exc:
            if exc.__class__.__name__ == 'HumanChallengeError':
                raise
            self.cancel()
            raise _error('human_session_not_found', 404) from None
        self.sleep(0.4)
        self._close_opened()
        return self.frame()

    def resume(self):
        if not self.active or not self._taken():
            return {'state': 'continuation_not_ready', 'requiresNewFrame': True}
        url, name = self.link
        headers = self._as_browser(url)
        self.cancel()
        return {'state': 'uri_targets_ready', 'parts': [{'url': url, 'filename': name, **({'headers': headers} if headers else {})}], 'browserClosed': True}

    def _as_browser(self, url):
        """What the console's browser itself would send with this download: its cookies for that address, its name and
        the page. A test (Call of Duty: Black Ops 4 · GoFile): GoFile serves its file only to
        the session that opened the page (cookie `accountToken`); taken without it, the link answered a web page.
        Values stay on the console, with the transfer, like those of GameDeck's own GoFile flow."""
        view, out = self.browser.view, {}
        try:
            cookies = (view.call('Network.getCookies', {'urls': [url]}) or {}).get('cookies') or []
            pairs = ['%s=%s' % (c['name'], c['value']) for c in cookies[:32] if isinstance(c, dict) and isinstance(c.get('name'), str) and isinstance(c.get('value'), str)]
            if not pairs:
                return {}  # no session to carry: the link alone, as before
            out['Cookie'] = '; '.join(pairs)
            agent = ((view.call('Runtime.evaluate', {'expression': 'navigator.userAgent', 'returnByValue': True}) or {}).get('result') or {}).get('value')
            if isinstance(agent, str) and agent:
                out['User-Agent'] = agent
            page = getattr(self.browser, 'page', None)
            if out and page is not None and getattr(page, 'scheme', '') == 'https':
                out['Referer'] = urllib.parse.urlunsplit(page._replace(fragment=''))
        except (OSError, ValueError, RuntimeError, KeyError, TypeError, AttributeError):
            return {}
        return {key: value for key, value in out.items() if len(value) <= 4096 and not any(ch in value for ch in '\r\n\x00')}

    def cancel(self):
        browser, self.browser, self.frame_id = self.browser, None, ''
        if browser is not None:
            browser.close()


# A file hoster hands over an archive. A page — or the advertising it was replaced by — that starts the download of a
# program is not handing over the game: it is refused, unless the source itself named a file of that very kind.
PROGRAMS = ('exe', 'msi', 'bat', 'cmd', 'scr', 'com', 'pif', 'js', 'vbs', 'ps1', 'hta', 'cpl', 'lnk', 'jar', 'apk', 'dmg', 'pkg', 'deb', 'rpm', 'sh', 'run', 'appimage')


def sends_back(host):
    """A hoster that sends a visitor not coming from the linking site to that site: its page is asked again from there
    (the hosters this is done for: Buzzheavier, FileDitch)."""
    from .direct_hoster_buzz import HOSTS as BUZZ
    from .direct_hoster_fileditch import HOSTS as DITCH
    host = str(host or '').casefold().removeprefix('www.')
    return any(host == own or host.endswith('.' + own) for own in BUZZ + DITCH)


def _kind(name):
    return str(name or '').rsplit('.', 1)[-1].casefold() if '.' in str(name or '') else ''


def parts_from(doc, name='', expected=''):
    """Download parts of one link taken from the console's browser: the page's own file name unless the source gave one.

    `expected`: the file name the source announced for this method, when it did."""
    from .phone_links import _UNSAFE, _filename, https
    out = []
    for index, row in enumerate([row for row in doc.get('parts') or [] if isinstance(row, dict)][:4]):
        url = https(row.get('url'))
        if not url:
            return []
        said = _UNSAFE.sub('_', str(row.get('filename') or '')).strip(' .')[:200]
        offered = said or _filename(url, index, '')
        if _kind(offered) in PROGRAMS and _kind(expected or name) != _kind(offered):
            host = urllib.parse.urlsplit(url).hostname or ''
            raise ValueError(tr(f'Refusé : la page a lancé le téléchargement d’un programme (« {offered[:80]} », depuis {host}), pas d’une archive de jeu. '
                             'Toucher « Recommencer » pour revenir à la page de l’hébergeur, ou essayer un autre hébergeur.', f'Refused: the page started downloading a program (“{offered[:80]}”, from {host}), not a game archive. Touch “Start again” to go back to the host’s page, or try another host.'))
        part = {'url': url, 'filename': name or said or _filename(url, index, ''), '_aria2c_ready': True}
        sent = row.get('headers') if isinstance(row.get('headers'), dict) else {}
        kept = {key: value for key, value in sent.items() if key in ('Cookie', 'User-Agent', 'Referer') and isinstance(value, str) and value
                and len(value) <= 4096 and not any(ch in value for ch in '\r\n\x00')}
        if kept:
            part['_headers'] = kept  # the browser's own, for a hoster that serves its file only to the session that opened the page
        out.append(part)
    return out
