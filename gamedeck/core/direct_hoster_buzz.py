"""Buzzheavier: the file page, then the request its own « Download File » button sends.

Measured on a console (World at War · SteamRIP): the hoster answers a waiting page to plain HTTP
clients, and sends a browser that comes from nowhere to the site the file is linked from. Coming back to the page
from that site, as a visitor following the link there would, it serves the file page: a button whose request
(`hx-get="/<id>/download?t=…"`) is answered 204 with the file address in `HX-Redirect`. No CAPTCHA, no wait.
Everything happens in a hidden view of the console's own browser (see console_browser), for this hoster
only. The result must be an HTTPS address of the hoster's own domain.
"""
import html
import re
import urllib.parse

from .network_redirect import ensure_public_https_target
from .safety import safe_filename
from .i18n import tr

HOSTS = ('buzzheavier.com', 'bzzhr.to', 'bzzhr.co')
_ID = re.compile(r'[A-Za-z0-9]{6,40}')
_BUTTON = re.compile(r'hx-get\s*=\s*"(/[A-Za-z0-9]{6,40}/download\?t=[A-Za-z0-9._~-]{8,400})"')
_TITLE = re.compile(r'<title>\s*([^<]{1,300}?)\s*</title>', re.I)
_GONE = ('file not found', 'not found', 'has been deleted', 'was deleted', 'no longer available')


def page_id(url):
    """(host, identifier) of a Buzzheavier file page — `https://<host>/<id>` or its `/download` form — else None."""
    try:
        parts = urllib.parse.urlsplit(str(url or ''))
    except ValueError:
        return None
    host = (parts.hostname or '').casefold().removeprefix('www.')
    bits = [bit for bit in (parts.path or '').split('/') if bit]
    if parts.scheme != 'https' or host not in HOSTS or parts.username is not None or parts.port not in (None, 443):
        return None
    if not bits or len(bits) > 2 or not _ID.fullmatch(bits[0]) or (len(bits) == 2 and bits[1] != 'download'):
        return None
    return host, bits[0]


def _direct(url):
    try:
        parts = urllib.parse.urlsplit(url)
    except ValueError:
        return False
    host = (parts.hostname or '').casefold()
    return parts.scheme == 'https' and parts.username is None and parts.port in (None, 443) and any(host == own or host.endswith('.' + own) for own in HOSTS)


def resolve_buzzheavier(url, *, browser=None):
    """[{url, filename}] for a Buzzheavier page; None when the address is not one."""
    found = page_id(url)
    if not found:
        return None
    host, ident = found
    if browser is None:
        from .console_browser import ConsoleBrowser
        browser = ConsoleBrowser(HOSTS)
    if not browser.available:
        raise RuntimeError(tr('Buzzheavier : cet hébergeur ne répond qu’à un navigateur — celui de la console (client Steam) est indisponible', 'Buzzheavier: this host only answers a browser — the console’s (Steam client) is unavailable'))
    page = f'https://{host}/{ident}'
    try:
        try:
            _status, _headers, text = browser.request(page, headers={'Accept': 'text/html'}, back=True)
        except RuntimeError as exc:
            raise RuntimeError(tr(f'Buzzheavier : page inaccessible ({exc})', f'Buzzheavier: page unreachable ({exc})')) from exc
        button = _BUTTON.search(html.unescape(text))
        if not button or not button.group(1).startswith(f'/{ident}/'):
            gone = any(mark in text.casefold() for mark in _GONE)
            raise RuntimeError(tr('Buzzheavier : fichier introuvable ou supprimé', 'Buzzheavier: file not found or deleted') if gone else tr('Buzzheavier : bouton de téléchargement introuvable', 'Buzzheavier: download button not found'))
        try:
            status, headers, _body = browser.request(f'https://{host}{button.group(1)}', headers={'HX-Request': 'true', 'HX-Current-URL': page})
        except RuntimeError as exc:
            raise RuntimeError(tr(f'Buzzheavier : demande du lien refusée ({exc})', f'Buzzheavier: link request refused ({exc})')) from exc
    finally:
        browser.close()
    target = headers.get('hx-redirect', '').strip()
    direct = urllib.parse.urljoin(page, target) if target else ''
    if status == 429:
        raise RuntimeError(tr('Buzzheavier : limite de requêtes atteinte, réessayer plus tard', 'Buzzheavier: request limit reached, try again later'))
    if not direct:
        raise RuntimeError(tr('Buzzheavier : aucun lien de téléchargement retourné', 'Buzzheavier: no download link returned'))
    if not _direct(direct):
        raise RuntimeError(tr('Buzzheavier : cible de téléchargement hors domaine refusée', 'Buzzheavier: download target outside the domain refused'))
    ensure_public_https_target(direct)
    title = _TITLE.search(text)
    fragment = urllib.parse.unquote(urllib.parse.urlsplit(str(url)).fragment)
    try:
        filename = safe_filename(html.unescape(title.group(1)).strip() if title else fragment or ident + '.bin')
    except Exception:
        filename = ident + '.bin'
    return [{'url': direct, 'filename': filename}]
