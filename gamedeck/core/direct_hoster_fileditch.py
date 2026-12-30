"""FileDitch: the file page, then the download its own « Télécharger » button starts.

Measured on a console (Solarpunk · Online-Fix), allowed. The link GameSourceHub announces
as ready is a page, not the file: a title, a download button, hidden fields with random names and a script; no CAPTCHA.
GameDeck does not read those fields. It opens the page in a hidden view of the console's browser and presses the
page's own button once, as a visitor does; the page starts a download, which GameDeck refuses in the browser and hands
to its own downloader (first bytes checked: the archive itself, 1.13 GB announced and served).

The page also loads an advertising script from another site; with it, the first press opens an advertising window
instead of the download. The view is opened with every other site refused (console_guard), so the script never
loads. If a CAPTCHA appears one day, this flow stops and says so.
"""
import html
import re
import urllib.parse

from .network_redirect import ensure_public_https_target
from .safety import safe_filename
from .i18n import tr

HOST = 'fileditchfiles.me'
# The same pages under the hoster's other names (measured: SteamRIP and Online-Fix links). Opened from nowhere, these
# send the visitor to the site that publishes the file; asked again from there, once, they show the file page.
HOSTS = (HOST, 'fileditchfiles.st', 'itsfileditchfiles.st')
BUTTON = 'a.btn-main'
_PATH = re.compile(r'/[A-Za-z0-9_-]{1,40}/[A-Za-z0-9_-]{6,80}/[^/?#]{1,255}')
_TITLE = re.compile(r'<title>\s*([^<]{1,300}?)\s*</title>', re.I)
_CAPTCHA = ('g-recaptcha', 'h-captcha', 'cf-turnstile', 'data-sitekey')


def page_of(url):
    """The address of a FileDitch file page (`https://<one of its hosts>/<store>/<id>/<name>`), else ''."""
    try:
        parts = urllib.parse.urlsplit(str(url or ''))
    except ValueError:
        return ''
    host = (parts.hostname or '').casefold().removeprefix('www.')
    if parts.scheme != 'https' or host not in HOSTS or parts.username is not None or parts.port not in (None, 443) or parts.query:
        return ''
    return f'https://{host}{parts.path}' if _PATH.fullmatch(parts.path or '') else ''


def resolve_fileditch(url, *, browser=None):
    """[{url, filename, _hoster_page}] for a FileDitch page; None when the address is not one."""
    page = page_of(url)
    if not page:
        return None
    if browser is None:
        from .console_browser import ConsoleBrowser
        browser = ConsoleBrowser(HOSTS, guard=())
    if not browser.available:
        raise RuntimeError(tr('FileDitch : cet hébergeur ne répond qu’à un navigateur — celui de la console (client Steam) est indisponible', 'FileDitch: this host only answers a browser — the console’s (Steam client) is unavailable'))
    try:
        try:
            _status, _headers, text = browser.request(page, headers={'Accept': 'text/html'}, touch=True, back=True)
        except RuntimeError as exc:
            raise RuntimeError(tr(f'FileDitch : page inaccessible ({exc})', f'FileDitch: page unreachable ({exc})')) from exc
        if 'btn-main' not in text.casefold():
            text = browser.read_again(8, 'btn-main') or text  # Reached from the publishing site, the page loads itself twice.
        low = text.casefold()
        if any(mark in low for mark in _CAPTCHA):
            raise RuntimeError(tr('FileDitch : CAPTCHA requis pour ce fichier — utiliser « QR téléphone » sur cette méthode', 'FileDitch: CAPTCHA required for this file — use “Phone QR” on this method'))
        if 'btn-main' not in low:
            gone = 'not found' in low or 'no longer' in low or 'deleted' in low or 'removed' in low
            raise RuntimeError(tr('FileDitch : fichier introuvable ou supprimé', 'FileDitch: file not found or deleted') if gone else tr('FileDitch : bouton de téléchargement introuvable dans la page', 'FileDitch: download button not found in the page'))
        try:
            direct, said = browser.press(BUTTON)
        except RuntimeError as exc:
            raise RuntimeError(tr(f'FileDitch : le téléchargement n’a pas démarré ({exc})', f'FileDitch: the download did not start ({exc})')) from exc
    finally:
        browser.close()
    try:
        parts = urllib.parse.urlsplit(direct)
    except ValueError:
        parts = None
    if not parts or parts.scheme != 'https' or not parts.hostname or parts.username is not None:
        raise RuntimeError(tr('FileDitch : cible de téléchargement refusée', 'FileDitch: download target refused'))
    ensure_public_https_target(direct)
    title = _TITLE.search(text)
    last = urllib.parse.unquote(page.rsplit('/', 1)[-1])
    try:
        filename = safe_filename(said or (html.unescape(title.group(1)).strip() if title else '') or last)
    except Exception:
        filename = 'fileditch.bin'
    return [{'url': direct, 'filename': filename, '_hoster_page': page}]
