"""MegaDB: the file page, the wait it announces, then the link its own « Download now » button follows.

Measured on a console (World at War · SteamRIP), allowed. The hoster serves a file page
only to a visitor coming from the site the file is published on (« Referrer not allowed » otherwise). Opened from that
site in a hidden view of the console's browser, the page holds a ten-second countdown (`var seconds = 10`) and the
address its button then goes to (`finalDownloadUrl`); going there starts the download, which GameDeck refuses in the
browser and hands to its own downloader. No CAPTCHA was shown; if one appears, this flow stops and says so.
The linking site is one GameDeck knows for the source of the release, never a value taken from the page.
"""
import html
import re
import time
import urllib.parse

from .network_redirect import ensure_public_https_target
from .safety import safe_filename
from .i18n import tr

HOST = 'megadb.net'
# Source of a release -> the site its files are published on.
SITES = {'steamrip': 'https://steamrip.com/'}
MAX_WAIT, MARGIN = 60.0, 1.5
_ID = re.compile(r'[A-Za-z0-9]{8,24}')
_SECONDS = re.compile(r'\bvar\s+seconds\s*=\s*(\d{1,3})\s*;')
_FINAL = re.compile(r"\bvar\s+finalDownloadUrl\s*=\s*'(https://megadb\.net/[A-Za-z0-9]{8,24}\?pt=[A-Za-z0-9%._~-]{8,600})'")
_TITLE = re.compile(r'<title>\s*([^<]{1,300}?)\s*(?:-\s*MegaDB\s*)?</title>', re.I)
_CAPTCHA = ('g-recaptcha', 'h-captcha', 'cf-turnstile', 'data-sitekey')


def page_id(url):
    """Identifier of a MegaDB file page (`https://megadb.net/<id>`), else ''."""
    try:
        parts = urllib.parse.urlsplit(str(url or ''))
    except ValueError:
        return ''
    host = (parts.hostname or '').casefold().removeprefix('www.')
    ident = (parts.path or '').strip('/')
    if parts.scheme != 'https' or host != HOST or parts.username is not None or parts.port not in (None, 443) or parts.query:
        return ''
    return ident if _ID.fullmatch(ident) else ''


def source_key(url, origin=''):
    """Which known source this page is linked from: the release's own source, or the one kept with the page for a resume."""
    key = re.sub(r'[^a-z0-9]', '', str(origin or '').casefold())
    if key in SITES:
        return key
    fragment = urllib.parse.urlsplit(str(url or '')).fragment
    return fragment[4:] if fragment.startswith('via=') and fragment[4:] in SITES else ''


def resolve_megadb(url, origin='', *, browser=None, sleep=time.sleep):
    """[{url, filename, _hoster_page}] for a MegaDB page; None when the address is not one."""
    ident = page_id(url)
    if not ident:
        return None
    key = source_key(url, origin)
    if browser is None:
        from .console_browser import ConsoleBrowser
        browser = ConsoleBrowser((HOST,))
    if not browser.available:
        raise RuntimeError(tr('MegaDB : cet hébergeur ne répond qu’à un navigateur — celui de la console (client Steam) est indisponible', 'MegaDB: this host only answers a browser — the console’s (Steam client) is unavailable'))
    page = f'https://{HOST}/{ident}'
    try:
        try:
            _status, _headers, text = browser.request(page, headers={'Accept': 'text/html'}, via=SITES.get(key, ''))
        except RuntimeError as exc:
            raise RuntimeError(tr(f'MegaDB : page inaccessible ({exc})', f'MegaDB: page unreachable ({exc})')) from exc
        low = text.casefold()
        if 'referrer not allowed' in low:
            raise RuntimeError(tr('MegaDB : ce fichier n’est servi qu’aux visiteurs du site qui le publie' + ('' if key else ', et le Catalogue ne connaît pas ce site pour cette source'),
                                 'MegaDB: this file is served only to visitors of the site that publishes it' + ('' if key else ', and the Catalog does not know that site for this source')))
        final = _FINAL.search(html.unescape(text))
        if not final or f'/{ident}?' not in final.group(1):
            gone = 'file not found' in low or 'no longer available' in low
            raise RuntimeError(tr('MegaDB : fichier introuvable ou supprimé', 'MegaDB: file not found or deleted') if gone else tr('MegaDB : lien de téléchargement introuvable dans la page', 'MegaDB: download link not found in the page'))
        if any(mark in low for mark in _CAPTCHA):
            raise RuntimeError(tr('MegaDB : CAPTCHA requis pour ce fichier — utiliser « QR téléphone » sur cette méthode', 'MegaDB: CAPTCHA required for this file — use “Phone QR” on this method'))
        seconds = _SECONDS.search(text)
        wait = min(float(seconds.group(1)) if seconds else 10.0, MAX_WAIT) + MARGIN
        from .direct_hoster_more import imposed_wait
        imposed_wait('MegaDB', wait)  # Shown on the transfer when it is the transfer asking; never announced: the page is already open.
        sleep(wait)  # The countdown the page shows before its button.
        try:
            direct, said = browser.download_address(final.group(1))
        except RuntimeError as exc:
            raise RuntimeError(tr(f'MegaDB : le téléchargement n’a pas démarré ({exc})', f'MegaDB: the download did not start ({exc})')) from exc
    finally:
        browser.close()
    try:
        parts = urllib.parse.urlsplit(direct)
    except ValueError:
        parts = None
    if not parts or parts.scheme != 'https' or not parts.hostname or parts.username is not None:
        raise RuntimeError(tr('MegaDB : cible de téléchargement refusée', 'MegaDB: download target refused'))
    ensure_public_https_target(direct)
    title = _TITLE.search(text)
    try:
        filename = safe_filename(said or (html.unescape(title.group(1)).strip() if title else '') or ident + '.bin')
    except Exception:
        filename = ident + '.bin'
    return [{'url': direct, 'filename': filename, '_hoster_page': page + ('#via=' + key if key else '')}]
