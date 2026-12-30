"""A repository's GitHub releases read without wearing out the API's quota.

GitHub lets a console without a token ask its API 60 times an hour. GameDeck's sources of portable games and its own
tools asked it again at each refresh, and a quota spent said « GitHub API: réponse inattendue ».
- Each answer is kept with its ``ETag``; the next question carries ``If-None-Match``: an answer « not modified » (304)
  costs nothing of the quota, and the kept list is used.
- On a refusal of the quota (403 or 429), the host is paused for the time it says (``Retry-After``, else its reset
  time, at most an hour): nothing is asked of the API meanwhile.
- Meanwhile, the latest release is read from github.com's own pages (the same as Mango's way, MIT): its tag from the
  redirection of ``/releases/latest``, its files from ``/releases/expanded_assets/<tag>``. A file whose SHA-256 the page
  does not show is not offered: GameDeck never downloads without checking; it waits for the API.
- Without network: « Hors ligne » / « Offline », the last list known kept by the caller.
- every question to api.github.com goes through here, the dependencies' (GE-Proton, UMU),
  qBittorrent's and a source's test included: ``secure_fetch.fetch_json`` hands an API address to ``fetch_json`` below.
"""
from __future__ import annotations

import html
import json
import re
import ssl
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import quote

from .i18n import tr

API = 'https://api.github.com'
WEB = 'https://github.com'
MAX_BYTES = 4 * 1024 * 1024
_HEADERS = {'User-Agent': 'GameDeck/2.2', 'Accept': 'application/vnd.github+json', 'X-GitHub-Api-Version': '2026-03-10'}
_lock = threading.Lock()
_etags: dict = {}        # url -> (etag, document)
_paused_until = {'api.github.com': 0.0}


class Offline(RuntimeError):
    pass


def _context():
    try:
        from .secure_fetch import ca_bundle
        return ssl.create_default_context(cafile=ca_bundle() or None)
    except Exception:
        return ssl.create_default_context()


def _open(req, timeout):
    return urllib.request.urlopen(req, timeout=timeout, context=_context())   # noqa: S310 (https only, below)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _head_location(url, timeout):
    opener = urllib.request.build_opener(_NoRedirect, urllib.request.HTTPSHandler(context=_context()))
    req = urllib.request.Request(url, method='HEAD', headers={'User-Agent': _HEADERS['User-Agent']})
    try:
        with opener.open(req, timeout=timeout) as r:
            return r.headers.get('Location') or ''
    except urllib.error.HTTPError as e:
        return e.headers.get('Location') or '' if e.code in (301, 302, 303, 307, 308) else ''


def paused(now=None) -> float:
    """Seconds left before the API may be asked again (0: it may)."""
    with _lock:
        return max(0.0, _paused_until['api.github.com'] - (time.time() if now is None else now))


def _pause_from(headers, now):
    wait = 0.0
    try:
        wait = float(headers.get('Retry-After') or 0)
    except (TypeError, ValueError):
        wait = 0.0
    if not wait:
        try:
            wait = float(headers.get('X-RateLimit-Reset') or 0) - now
        except (TypeError, ValueError):
            wait = 0.0
    wait = min(3600.0, max(60.0, wait))
    with _lock:
        _paused_until['api.github.com'] = now + wait


def api_json(path, opener=None, timeout=15, now=None, max_bytes=MAX_BYTES):
    """The API's document at ``path`` (``/repos/o/r/releases?per_page=10``); the kept one on 304. Raises ``Offline`` without
    network, ``PermissionError`` while the quota is spent (the host paused), ``ValueError`` on anything else."""
    url = API + path
    now = time.time() if now is None else now
    if paused(now):
        raise PermissionError('quota')
    headers = dict(_HEADERS)
    with _lock:
        kept = _etags.get(url)
    if kept:
        headers['If-None-Match'] = kept[0]
    req = urllib.request.Request(url, headers=headers)
    try:
        with (opener or _open)(req, timeout) as r:
            data = r.read(max_bytes + 1)
            if len(data) > max_bytes:
                raise ValueError('too large')
            doc = json.loads(data.decode('utf-8'))
            tag = r.headers.get('ETag') or ''
            if tag:
                with _lock:
                    if len(_etags) > 256:
                        _etags.clear()
                    _etags[url] = (tag, doc)
            return doc
    except urllib.error.HTTPError as e:
        if e.code == 304 and kept:
            return kept[1]
        if e.code in (403, 429):
            _pause_from(e.headers or {}, now)
            raise PermissionError('quota') from None
        raise ValueError(f'HTTP {e.code}') from None
    except urllib.error.URLError as e:
        raise Offline(str(e.reason)) from None
    except OSError as e:
        raise Offline(type(e).__name__) from None


def is_api(url) -> bool:
    return str(url or '').startswith(API + '/')


def fetch_json(url, *, headers=None, timeout=15, max_bytes=MAX_BYTES, opener=None, now=None, **_):
    """``secure_fetch.fetch_json``'s shape for an api.github.com address: (document, facts). The ETag and the pause of
    ``api_json`` apply; a failure is a ``RuntimeError`` whose words a player can read (« Hors ligne », the quota)."""
    if not is_api(url):
        raise ValueError(tr('Adresse GitHub inattendue', 'Unexpected GitHub address'))
    try:
        return api_json(str(url)[len(API):], opener=opener, timeout=timeout, now=now, max_bytes=max(1, int(max_bytes or MAX_BYTES))), {'backend': 'github', 'status': 200}
    except (Offline, PermissionError, ValueError) as exc:
        raise RuntimeError(said(exc)) from None


_ASSET = re.compile(r'href="(/[^"/]+/[^"/]+/releases/download/[^"]+)"')
_SHA = re.compile(r'sha256:([0-9a-f]{64})')


def latest_from_pages(owner, repo, head=None, get=None, timeout=15):
    """The latest release read from github.com's pages, as the API would give it (tag, assets with their ``digest``), or
    None. Only files whose SHA-256 the page shows are kept."""
    base = f'{WEB}/{quote(owner)}/{quote(repo)}'
    location = (head or _head_location)(f'{base}/releases/latest', timeout)
    m = re.search(r'/releases/tag/([^/?#]+)$', str(location or ''))
    if not m:
        return None
    tag = m.group(1)
    if get is None:
        def get(url, t):
            with _open(urllib.request.Request(url, headers={'User-Agent': _HEADERS['User-Agent']}), t) as r:
                return r.read(MAX_BYTES).decode('utf-8', 'replace')
    page = get(f'{base}/releases/expanded_assets/{tag}', timeout)
    assets, seen = [], set()
    for chunk in re.split(r'<li\b', page)[1:]:
        a, s = _ASSET.search(chunk), _SHA.search(chunk)
        if not a or not s:
            continue   # no checksum shown: never offered
        href = html.unescape(a.group(1))
        if f'/releases/download/{tag}/' not in href:
            continue
        name = href.rsplit('/', 1)[-1]
        if name in seen:
            continue
        seen.add(name)
        assets.append({'name': urllib.request.url2pathname(name) if '%' in name else name, 'browser_download_url': WEB + href,
                       'digest': 'sha256:' + s.group(1), 'size': 0})
    return {'tag_name': urllib.request.url2pathname(tag), 'name': tag, 'draft': False, 'prerelease': False, 'assets': assets,
            'html_url': f'{base}/releases/tag/{tag}', 'body': ''} if assets else None


def releases(owner, repo, per_page=10, opener=None, head=None, get=None, now=None):
    """The repository's releases (newest first) from the API, else the latest one from its pages while the quota is spent.
    Raises ``Offline`` (« Hors ligne ») without network, ``ValueError`` when neither way gives anything."""
    try:
        doc = api_json(f'/repos/{quote(owner)}/{quote(repo)}/releases?per_page={int(per_page)}', opener=opener, now=now)
        if isinstance(doc, list):
            return doc
        raise ValueError('unexpected')
    except PermissionError:
        try:
            one = latest_from_pages(owner, repo, head=head, get=get)
        except (urllib.error.URLError, OSError) as e:
            raise Offline(type(e).__name__) from None
        if one:
            return [one]
        raise ValueError(tr('GitHub limite les demandes : nouvel essai plus tard', 'GitHub limits the requests: trying again later'))


def said(exc) -> str:
    """What a player reads for a failure of this module."""
    if isinstance(exc, Offline):
        return tr('Hors ligne', 'Offline')
    if isinstance(exc, PermissionError):
        return tr('GitHub limite les demandes : nouvel essai plus tard', 'GitHub limits the requests: trying again later')
    return str(exc) if isinstance(exc, ValueError) and str(exc) and 'HTTP' not in str(exc) and str(exc) != 'unexpected' else tr('GitHub ne répond pas comme prévu', 'GitHub did not answer as expected')
