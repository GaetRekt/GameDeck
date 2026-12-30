"""PearCrypt: a container of links. Its own public interface lists the mirrors; the files are at other hosters.

Measured with Hotline Miami · AstralGames. The page
`https://pearcrypt.lol/container/<uuid>` is an application that asks `GET /api/container/<uuid>` (title,
`is_protected`) then `GET /api/container/<uuid>/mirrors` (`mirrors[].links[]`: `url`, `host_name`, `file_name`,
`is_alive`). No CAPTCHA and no account for a container that is not protected; a protected one asks for a password,
which a person types (« QR téléphone »).

A container only says where the files are. GameDeck downloads from a mirror whose every link is at a hoster it
already downloads from by itself, in the container's order; when no mirror is, it says at which hosters the files
are and stops. No hoster is added by a container.
"""
import re
import urllib.parse
from .i18n import tr

HOST = 'pearcrypt.lol'
_UUID = re.compile(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}')


def container_id(url):
    """Identifier of a PearCrypt container page (`https://pearcrypt.lol/container/<uuid>`), else ''."""
    try:
        parts = urllib.parse.urlsplit(str(url or ''))
    except ValueError:
        return ''
    host = (parts.hostname or '').casefold().removeprefix('www.')
    if parts.scheme != 'https' or host != HOST or parts.username is not None or parts.port not in (None, 443) or parts.query:
        return ''
    found = re.fullmatch(r'/container/([0-9a-fA-F-]{36})/?', parts.path or '')
    ident = found.group(1).casefold() if found else ''
    return ident if _UUID.fullmatch(ident) else ''


def _https(url):
    try:
        parts = urllib.parse.urlsplit(str(url or ''))
    except ValueError:
        return ''
    return str(url) if parts.scheme == 'https' and parts.hostname and parts.username is None and len(str(url)) <= 2048 else ''


def mirrors_of(document):
    """[[{url, filename}]] — the mirrors of a container in its own order, each with its links that are alive."""
    rows = document.get('mirrors') if isinstance(document, dict) else None
    out = []
    for mirror in sorted((row for row in rows or [] if isinstance(row, dict)), key=lambda row: row.get('order_index') if type(row.get('order_index')) is int else 0)[:16]:
        links = []
        for link in (mirror.get('links') or [])[:64] if isinstance(mirror.get('links'), list) else []:
            if not isinstance(link, dict) or link.get('is_alive') is False:
                continue
            url = _https(link.get('url'))
            if url and container_id(url) == '':
                links.append({'url': url, 'filename': str(link.get('file_name') or '')[:255]})
        if links:
            out.append(links)
    return out


def _fetch_json(address):
    from .secure_fetch import fetch_json_request
    return fetch_json_request(address, headers={'Accept': 'application/json', 'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 GameDeck/2.2'}, timeout=15, max_bytes=512 * 1024)[0]


def container_mirrors(url, fetch=None):
    """The mirrors of a container that is not protected, for a person to open one: [[{url, filename}]]; [] otherwise."""
    ident = container_id(url)
    if not ident:
        return []
    fetch = fetch or _fetch_json
    try:
        about = fetch(f'https://{HOST}/api/container/{ident}')
        if not isinstance(about, dict) or (about.get('container') or {}).get('is_protected') is not False:
            return []
        return mirrors_of(fetch(f'https://{HOST}/api/container/{ident}/mirrors'))
    except Exception:
        return []


def resolve_pearcrypt(url, origin='', *, fetch=None, known=None, resolve=None):
    """Parts for a PearCrypt container whose files are at a hoster GameDeck downloads from; None when the address is not one."""
    ident = container_id(url)
    if not ident:
        return None
    fetch = fetch or _fetch_json
    if known is None or resolve is None:
        from .direct_hoster_extra import can_resolve_extra_hoster, resolve_extra_hoster
        known = known or can_resolve_extra_hoster
        resolve = resolve or (lambda page: (resolve_extra_hoster(page, origin) or ('', []))[1])
    base = f'https://{HOST}/api/container/{ident}'
    try:
        about = fetch(base)
    except Exception as exc:
        gone = getattr(exc, 'code', 0) == 404
        raise RuntimeError(tr('PearCrypt : conteneur introuvable ou supprimé', 'PearCrypt: container not found or deleted') if gone else tr(f'PearCrypt : conteneur inaccessible ({exc})', f'PearCrypt: container unreachable ({exc})')) from exc
    container = about.get('container') if isinstance(about, dict) else None
    if not isinstance(container, dict):
        raise RuntimeError(tr('PearCrypt : conteneur introuvable ou supprimé', 'PearCrypt: container not found or deleted'))
    if container.get('is_protected') is not False:
        raise RuntimeError(tr('PearCrypt : ce conteneur est protégé par un mot de passe — utiliser « QR téléphone » sur cette méthode', 'PearCrypt: this container is password-protected — use “Phone QR” on this method'))
    try:
        mirrors = mirrors_of(fetch(base + '/mirrors'))
    except RuntimeError:
        raise
    except Exception as exc:
        raise RuntimeError(tr(f'PearCrypt : miroirs inaccessibles ({exc})', f'PearCrypt: mirrors unreachable ({exc})')) from exc
    if not mirrors:
        raise RuntimeError(tr('PearCrypt : ce conteneur ne liste plus aucun lien vivant', 'PearCrypt: this container no longer lists any live link'))
    last = None
    for links in mirrors:
        if not all(known(link['url']) for link in links):
            continue
        try:
            parts = []
            for link in links:
                for part in resolve(link['url']) or []:
                    row = dict(part)
                    row.setdefault('_hoster_page', link['url'])  # The mirror's own page: enough to ask it again after a restart.
                    parts.append(row)
            if parts:
                return parts
        except RuntimeError as exc:
            last = exc  # This mirror refused: the next one of the container is tried.
    if last is not None:
        raise RuntimeError(tr(f'PearCrypt : {last}', f'PearCrypt: {last}'))
    hosts = sorted({(urllib.parse.urlsplit(link['url']).hostname or '').removeprefix('www.') for links in mirrors for link in links})
    raise RuntimeError(tr('PearCrypt : les fichiers de ce conteneur sont chez ' + ', '.join(hosts[:4]) + ', que le Catalogue ne télécharge pas seul — utiliser « QR téléphone » sur cette méthode',
                          'PearCrypt: the files of this container are at ' + ', '.join(hosts[:4]) + ', which the Catalog does not download alone — use “Phone QR” on this method'))
