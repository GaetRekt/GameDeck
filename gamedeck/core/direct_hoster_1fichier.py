"""1fichier, free download: the page imposes a wait, then its own form hands the link over.

Read: the file page holds one form (`f1`) posting back to the same address, a JavaScript
countdown (`var ct = 60`) and a button that is enabled when it ends and only submits that form. No CAPTCHA, no account.
GameDeck does what the page asks of a visitor: it waits the announced time, then sends the form once. Nothing is
shortened or skipped; a file that is gone, protected by a password, or a free quota still running raise as such.
HTTPS only, the hoster's own origin for both requests, a file host of the same domain for the result.
"""
import html
import re
import time
import urllib.parse

from .network_redirect import ensure_public_https_target
from .safety import safe_filename
from .i18n import tr

HOST = '1fichier.com'
MAX_WAIT, MARGIN = 180.0, 2.0
_ID = re.compile(r'[a-z0-9]{8,40}')
_FORM = re.compile(r'<form\b[^>]*\bid\s*=\s*"f1"[^>]*>(.*?)</form>', re.I | re.S)
_ACTION = re.compile(r'<form\b[^>]*\bid\s*=\s*"f1"[^>]*\baction\s*=\s*"([^"]+)"', re.I)
_HIDDEN = re.compile(r'<input\b[^>]*\btype\s*=\s*"hidden"[^>]*>', re.I)
_ATTR = lambda name: re.compile(r'\b' + name + r'\s*=\s*"([^"]*)"', re.I)
_COUNT = re.compile(r'\bvar\s+ct\s*=\s*(\d{1,4})\s*;')
_QUOTA = re.compile(r'(?:attendre encore|must wait|have to wait)\D{0,60}?(\d{1,4})\s*minute', re.I)
_NAME = re.compile(r'<span\b[^>]*class\s*=\s*"tier-name"[^>]*>([^<]{1,300})</span>', re.I)
_LINK = re.compile(r'href\s*=\s*"(https://[a-z0-9-]{1,40}\.1fichier\.com/[A-Za-z0-9_-]{4,200})"', re.I)
_GONE = ('could not be found', 'has been deleted', 'n\'existe pas', 'n’existe pas', 'a été supprimé', 'file not found')


def file_id(url):
    """Identifier of a 1fichier file page (`https://1fichier.com/?<id>`), else ''."""
    try:
        parts = urllib.parse.urlsplit(str(url or ''))
    except ValueError:
        return ''
    host = (parts.hostname or '').casefold().removeprefix('www.')
    if parts.scheme != 'https' or host != HOST or parts.username is not None or parts.port not in (None, 443) or parts.path not in ('', '/'):
        return ''
    first = parts.query.split('&', 1)[0]
    return first if _ID.fullmatch(first) else ''


def _direct(url):
    try:
        parts = urllib.parse.urlsplit(url)
    except ValueError:
        return False
    host = (parts.hostname or '').casefold()
    return parts.scheme == 'https' and host.endswith('.' + HOST) and parts.username is None and parts.port in (None, 443)


class Quota(RuntimeError):
    """The hoster's own delay between two free downloads; `retry_after` in seconds."""

    def __init__(self, minutes, filename=''):
        super().__init__(tr(f'1fichier : un téléchargement gratuit a déjà eu lieu depuis cette connexion — l’hébergeur demande d’attendre encore {minutes} min avant le suivant', f'1fichier: a free download already took place from this connection — the host asks to wait {minutes} more min before the next one'))
        self.retry_after, self.filename = minutes * 60, filename


def _named(text, fallback):
    """The file name the page shows, as a safe name."""
    named = _NAME.search(text)
    said = html.unescape(named.group(1)).strip() if named else fallback
    if not said:
        return ''  # No name is not a name: a transfer is never created for a file the page did not name.
    try:
        return safe_filename(said)
    except Exception:
        return ''


def _quota(found, text=''):
    return Quota(int(found.group(1)), _named(text, ''))


def _fields(form):
    """The hidden fields of the page's form, as its button would send them."""
    fields = {}
    for tag in _HIDDEN.findall(form)[:12]:
        name, value = _ATTR('name').search(tag), _ATTR('value').search(tag)
        if name and len(name.group(1)) <= 64:
            fields[name.group(1)] = html.unescape(value.group(1))[:512] if value else ''
    return fields


def resolve_1fichier(url, *, session=None, sleep=time.sleep, waiting=None, clock=time.monotonic):
    """[{url, filename}] for a 1fichier page, after the wait the page imposes. `waiting(seconds)` is told before it starts."""
    ident = file_id(url)
    if not ident:
        return None
    if session is None:
        from .direct_hoster_flows import HosterSession
        session = HosterSession()
    page = f'https://{HOST}/?{ident}'
    try:
        status, _headers, text = session.request(page, headers={'Accept': 'text/html,application/xhtml+xml'})
    except Exception as exc:
        raise RuntimeError(tr(f'1fichier : page inaccessible ({exc})', f'1fichier: page unreachable ({exc})')) from exc
    low = text.casefold()
    if status == 404 or any(mark in low for mark in _GONE):
        raise RuntimeError(tr('1fichier : fichier introuvable ou supprimé', '1fichier: file not found or deleted'))
    if not 200 <= status < 300:
        raise RuntimeError(tr(f'1fichier : page indisponible (HTTP {status})', f'1fichier: page unavailable (HTTP {status})'))
    quota = _QUOTA.search(text)
    if quota:  # Measured: after one free download the page keeps its form and announces « attendre encore 230 minutes ».
        raise _quota(quota, text)
    form = _FORM.search(text)
    action = _ACTION.search(text)
    if not form or not action or file_id(html.unescape(action.group(1))) != ident:
        raise RuntimeError(tr('1fichier : formulaire de téléchargement introuvable', '1fichier: download form not found'))
    if re.search(r'<input\b[^>]*\bname\s*=\s*"pass"', form.group(1), re.I):
        raise RuntimeError(tr('1fichier : fichier protégé par mot de passe', '1fichier: password-protected file'))
    fields = _fields(form.group(1))
    count = _COUNT.search(text)
    wait = min(float(count.group(1)), MAX_WAIT) + MARGIN if count else 0.0
    opened = clock()

    def finish():
        """The rest of the visit: what remains of the wait, then the page's form — once more if the page shows its countdown again."""
        from .direct_hoster_more import report_wait
        sent, pause, since = fields, wait, opened
        for last in (False, True):
            remaining = pause - (clock() - since)
            if remaining > 0:
                report_wait(int(remaining + 0.5))
                if waiting:
                    waiting(int(remaining + 0.5))
                sleep(remaining)  # The wait the page imposes on every visitor before its button works.
            try:
                status, headers, answer = session.request(page, method='POST', data=sent, headers={'Referer': page, 'Accept': 'text/html,application/xhtml+xml'})
            except Exception as exc:
                raise RuntimeError(tr(f'1fichier : formulaire refusé ({exc})', f'1fichier: form refused ({exc})')) from exc
            location = headers.get('location', '').strip()
            direct = urllib.parse.urljoin(page, location) if status in (301, 302, 303, 307, 308) and location else ''
            if not direct:
                found = _LINK.search(html.unescape(answer))
                direct = found.group(1) if found else ''
            if direct:
                break
            quota = _QUOTA.search(answer)
            if quota:
                raise _quota(quota, text)
            again, counted = _FORM.search(answer), _COUNT.search(answer)
            if last or not again or not counted:
                raise RuntimeError(tr('1fichier : la page redemande d’attendre après l’envoi de son formulaire', '1fichier: the page asks to wait again after its form was sent') if again and counted else tr('1fichier : aucun lien de téléchargement retourné', '1fichier: no download link returned'))
            # The page shows its form and its countdown again: a visitor waits again and presses again, once.
            sent, pause, since = _fields(again.group(1)), min(float(counted.group(1)), MAX_WAIT) + MARGIN, clock()
        if not _direct(direct):
            raise RuntimeError(tr('1fichier : cible de téléchargement hors domaine refusée', '1fichier: download target outside the domain refused'))
        ensure_public_https_target(direct)
        fragment = urllib.parse.unquote(urllib.parse.urlsplit(str(url)).fragment)
        return [{'url': direct, 'filename': _named(text, fragment or ident + '.bin') or ident + '.bin'}]

    if wait:
        from .direct_hoster_more import Wait, announces
        name = _named(text, '')
        if announces() and name:  # From the game sheet: announced, and the transfer goes on with this same visit.
            raise Wait('1fichier', wait, name, finish)
    return finish()
