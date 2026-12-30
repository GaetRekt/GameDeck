"""Hoster flows ported from Hydra 4.3 that need a cookie session.

* **FuckingFast**: the current page posts (htmx) to ``/f/<id>/go`` and names the file in
  the ``HX-Redirect`` header; ``window.open(".../dl/...")`` pages still work as before.
  ``fuckingfast.net`` is the second official domain.
* **FileKeeper** (XFileSharing): ``data-code`` form → countdown → ``op=download2`` POST
  that redirects off-site to the real file.

HTTPS only, hard-coded origins, manual redirects, capped bodies; cookies live in this
request's jar only.  CAPTCHA/password pages raise — never bypassed.
"""
from __future__ import annotations

import html
import http.cookiejar
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request

from .secure_fetch import ca_bundle
from .safety import safe_filename
from .network_redirect import ensure_public_https_target
from .direct_hoster_curl import second_request; from .i18n import tr

UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 GameDeck/2.2'
FF_HOSTS = ('fuckingfast.co', 'fuckingfast.net')
FK_HOSTS = ('filekeeper.net', 'www.filekeeper.net')
_FF_LEGACY = re.compile(r'window\.open\(\s*["\'](https://(?:www\.)?fuckingfast\.(?:co|net)/dl/[^"\']+)["\']\s*\)', re.I)
_GO = re.compile(r'hx-post\s*=\s*["\'](/f/[A-Za-z0-9_-]{1,160}/go)["\']', re.I)
MAX_COUNTDOWN = 30.0


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class HosterSession:
    """Tiny HTTPS client: cookie jar, no automatic redirect, bounded reads."""

    def __init__(self, opener=None, curl=None):
        self.jar = http.cookiejar.CookieJar()
        # None: the second client is created only if a page refuses the first one (never with an injected opener).
        self.curl, self._own_opener, self.via_curl = curl, opener is None, False
        if opener is None:
            ctx = ssl.create_default_context(cafile=ca_bundle() or None)
            opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx),
                                                 urllib.request.HTTPCookieProcessor(self.jar), _NoRedirect())
        self.opener = opener

    def request(self, url, *, method='GET', headers=None, data=None, timeout=20, max_bytes=1_000_000):
        try:parsed=urllib.parse.urlsplit(str(url or ''))
        except ValueError:raise RuntimeError(tr('URL HTTPS invalide', 'Invalid HTTPS URL'))
        if parsed.scheme.casefold()!='https' or not parsed.hostname:raise RuntimeError(tr('HTTPS requis', 'HTTPS required'))
        if parsed.username is not None or parsed.password is not None:raise RuntimeError(tr('identifiants intégrés dans l’URL refusés', 'credentials embedded in the URL refused'))
        body = urllib.parse.urlencode(data).encode('ascii') if data is not None else None
        again = lambda status=None: second_request(self, status, url, method, {'User-Agent': UA, **(headers or {})}, body, timeout, max_bytes, ca_bundle)
        if self.via_curl:
            return again()
        req = urllib.request.Request(url, data=body, method=method, headers={'User-Agent': UA, **(headers or {})})
        try:
            resp = self.opener.open(req, timeout=timeout)
        except urllib.error.HTTPError as exc:  # 3xx (no auto-redirect), 4xx, 5xx: still a response
            resp = exc
        try:
            status = int(getattr(resp, 'status', None) or resp.getcode() or 0)
            if status == 403 and method == 'GET' and (second := again(status)) is not None:
                return second  # This host refuses Python's HTTP stack; the session continues with the second client.
            headers_out = {str(k).casefold(): str(v) for k, v in (resp.headers.items() if resp.headers else [])}
            text = ''
            if 200 <= status < 300:
                text = resp.read(max_bytes).decode('utf-8', 'replace')
            return status, headers_out, text
        finally:
            try:
                resp.close()
            except Exception:
                pass


def _host(url):
    try:
        return (urllib.parse.urlsplit(str(url or '')).hostname or '').casefold()
    except ValueError:
        return ''


def _name(value, fallback):
    raw = urllib.parse.unquote(str(value or '')).strip()
    try:
        return safe_filename(raw or fallback)
    except Exception:
        return safe_filename(fallback)


def is_fuckingfast_page(url):
    try:
        p = urllib.parse.urlsplit(str(url or ''))
    except ValueError:
        return False
    host = (p.hostname or '').casefold().removeprefix('www.')
    return p.scheme == 'https' and host in FF_HOSTS and bool((p.path or '').strip('/')) and not (p.path or '').startswith('/dl/')


def _ff_direct(url):
    try:
        p = urllib.parse.urlsplit(str(url or ''))
    except ValueError:
        return False
    return p.scheme == 'https' and (p.hostname or '').casefold().removeprefix('www.').removeprefix('dl.') in FF_HOSTS and (p.path or '').startswith('/dl/')  # `dl.`: where the file itself is served


def resolve_fuckingfast(url, *, session=None):
    if not is_fuckingfast_page(url):
        return None
    session = session or HosterSession()
    page = url.split('#', 1)[0]
    try:
        status, _headers, text = session.request(page, headers={'Accept': 'text/html,application/xhtml+xml'})
    except Exception as exc:
        raise RuntimeError(tr(f'FuckingFast : page inaccessible ({exc})', f'FuckingFast: page unreachable ({exc})')) from exc
    text = html.unescape(text).replace('\\/', '/')
    low = text.casefold()
    if status == 404 or 'file not found or deleted' in low:
        raise RuntimeError(tr('FuckingFast : fichier introuvable ou supprimé', 'FuckingFast: file not found or deleted'))
    if status == 429 or 'rate limit' in low:
        raise RuntimeError(tr('FuckingFast : limite de requêtes atteinte, réessayer plus tard', 'FuckingFast: request limit reached, try again later'))
    if not 200 <= status < 300:
        raise RuntimeError(tr('FuckingFast : page d’attente anti-robot (CAPTCHA) — utiliser « QR téléphone » sur cette méthode, ou réessayer plus tard', 'FuckingFast: anti-bot waiting page (CAPTCHA) — use “Phone QR” on this method, or try again later') if _headers.get('cf-mitigated') == 'challenge' else tr(f'FuckingFast : page indisponible (HTTP {status})', f'FuckingFast: page unavailable (HTTP {status})'))  # cf-mitigated: Cloudflare's waiting page, only a browser passes it
    direct = ''
    match = _FF_LEGACY.search(text)
    if match:
        direct = match.group(1)
    else:
        file_id = next((x for x in urllib.parse.urlsplit(page).path.split('/') if x), '')
        expected = f'/f/{file_id}/go'
        if not any(m.group(1) == expected for m in _GO.finditer(text)):
            if any(x in low for x in ('cf-turnstile', 'challenge-platform', 'just a moment')):
                raise RuntimeError(tr('FuckingFast : vérification anti-robot requise (CAPTCHA)', 'FuckingFast: anti-bot check required (CAPTCHA)'))
            raise RuntimeError(tr('FuckingFast : lien direct introuvable dans la page', 'FuckingFast: direct link not found in the page'))
        origin = 'https://' + (urllib.parse.urlsplit(page).hostname or FF_HOSTS[0])
        try:
            status, headers, _ = session.request(origin + expected, method='POST', data={},
                                                 headers={'HX-Request': 'true', 'HX-Current-URL': page, 'Referer': page})
        except Exception as exc:
            raise RuntimeError(tr(f'FuckingFast : demande du lien refusée ({exc})', f'FuckingFast: link request refused ({exc})')) from exc
        if status == 429:
            raise RuntimeError(tr('FuckingFast : limite de requêtes atteinte, réessayer plus tard', 'FuckingFast: request limit reached, try again later'))
        direct = urllib.parse.urljoin(origin + expected, headers.get('hx-redirect', '').strip()) if headers.get('hx-redirect') else ''
    if not _ff_direct(direct):
        raise RuntimeError(tr('FuckingFast : cible de téléchargement hors domaine refusée', 'FuckingFast: download target outside the domain refused'))
    frag = urllib.parse.urlsplit(url).fragment
    filename = _name(frag, 'download.bin') if frag and '.' in frag and not frag.casefold().startswith(('http:', 'https:')) \
        else _name(urllib.parse.urlsplit(direct).path.rsplit('/', 1)[-1], 'download.bin')
    return [{'url': direct, 'filename': filename}]


def is_filekeeper_page(url):
    try:
        p = urllib.parse.urlsplit(str(url or ''))
    except ValueError:
        return False
    return p.scheme == 'https' and (p.hostname or '').casefold() in FK_HOSTS and bool((p.path or '').strip('/'))


def _attr(text, name):
    m = re.search(r'data-' + re.escape(name) + r'\s*=\s*"([^"]*)"', text, re.I)
    return html.unescape(m.group(1)) if m else None


def _fk_follow(session, url, *, method='GET', data=None, headers=None):
    """Follow FileKeeper's own redirects; ``(status, text, url, left_site)``."""
    current = url
    for _ in range(6):
        status, hdrs, text = session.request(current, method=method, data=data, headers=headers)
        location = hdrs.get('location', '').strip()
        if status in {301, 302, 303, 307, 308} and location:
            nxt = urllib.parse.urljoin(current, location)
            if _host(nxt) not in FK_HOSTS:
                ensure_public_https_target(nxt)
                return status, '', nxt, True
            current, method, data = nxt, 'GET', None
            continue
        return status, text, current, False
    raise RuntimeError(tr('FileKeeper : trop de redirections', 'FileKeeper: too many redirects'))


def resolve_filekeeper(url, *, session=None, sleep=time.sleep):
    if not is_filekeeper_page(url):
        return None
    session = session or HosterSession()
    try:
        status, text, page, left = _fk_follow(session, url)
    except RuntimeError:
        raise
    except Exception as exc:
        raise RuntimeError(tr(f'FileKeeper : page inaccessible ({exc})', f'FileKeeper: page unreachable ({exc})')) from exc
    if status == 404:
        raise RuntimeError(tr('FileKeeper : fichier introuvable ou supprimé', 'FileKeeper: file not found or deleted'))
    if left or not 200 <= status < 300:
        raise RuntimeError(tr(f'FileKeeper : page indisponible (HTTP {status})', f'FileKeeper: page unavailable (HTTP {status})'))
    code = _attr(text, 'code')
    if not code:
        raise RuntimeError(tr('FileKeeper : formulaire de téléchargement introuvable', 'FileKeeper: download form not found'))
    if str(_attr(text, 'has-password') or '').casefold() == 'true':
        raise RuntimeError(tr('FileKeeper : fichier protégé par mot de passe', 'FileKeeper: password-protected file'))
    if str(_attr(text, 'has-captcha') or '').casefold() == 'true':
        raise RuntimeError(tr('FileKeeper : CAPTCHA requis pour ce fichier', 'FileKeeper: CAPTCHA required for this file'))
    try:
        countdown = max(0.0, min(float(_attr(text, 'countdown') or 0), MAX_COUNTDOWN))
    except ValueError:
        countdown = 0.0
    if countdown:
        sleep(countdown)  # Hydra honours the page countdown in case the server enforces it
    form = {'op': 'download2', 'id': code, 'rand': _attr(text, 'rand') or '', 'referer': _attr(text, 'referer') or '',
            'method_free': _attr(text, 'method') or 'Free download', 'down_direct': '1'}
    try:
        _status, _text, target, left = _fk_follow(session, page, method='POST', data=form,
                                                  headers={'Content-Type': 'application/x-www-form-urlencoded', 'Referer': page})
    except Exception as exc:
        raise RuntimeError(tr(f'FileKeeper : formulaire refusé ({exc})', f'FileKeeper: form refused ({exc})')) from exc
    if not left or not target.startswith('https://'):
        raise RuntimeError(tr('FileKeeper : aucun lien de téléchargement retourné', 'FileKeeper: no download link returned'))
    return [{'url': target, 'filename': _name(urllib.parse.urlsplit(target).path.rsplit('/', 1)[-1], code + '.bin')}]


__all__ = ['HosterSession', 'is_filekeeper_page', 'is_fuckingfast_page', 'resolve_filekeeper', 'resolve_fuckingfast']
