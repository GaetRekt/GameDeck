"""Appnetica: a file address that leads to a public folder of Mail Cloud, whose page lists the files and where they are.

Measured with Hotline Miami · Appnetica. `https://appnetica.com/file/<id>` answers 303 to `https://cloud.mail.ru/public/<a>/<b>`; that page,
public, holds its own listing (`"list":[{name, weblink, size, kind}]`) and the address its download buttons use
(`"weblink_get":{"url": …}`). A file is `<weblink_get>/<weblink>`: one redirect to the storage host, then the bytes
(`Range` accepted, size as listed). No CAPTCHA, no account, no wait, no cookie. The storage refuses a client that
does not name itself (403): the download carries the same `User-Agent` as GameDeck's page requests.

A folder may list several files (the Linux installer and a macOS image, here; a checksum file beside the Windows
installer in another). What is beside the game is set aside; then GameDeck takes the file the method
names, else the one that carries the release's version, else the only one that is not for another system, else the
game's own installer when the folder holds a GOG installer in several files (`hoster_installer_set`) — and
stops when it cannot tell: a person chooses then (« QR téléphone »). Nothing is guessed.
HTTPS only, hard-coded origins at every hop, bounded reads.
"""
import json
import re
import urllib.parse

from .network_redirect import ensure_public_https_target
from .safety import safe_filename
from .i18n import tr

APPNETICA, CLOUD = 'appnetica.com', 'cloud.mail.ru'
STORAGE = ('.cloud.mail.ru', '.datacloudmail.ru')
MAX_PAGE = 3_000_000
_FILE = re.compile(r'/file/[A-Za-z0-9_-]{4,64}')
_GAME = re.compile(r'(?:game=[A-Za-z0-9_-]{1,64})?')   # the only query the source puts on a file address
_PUBLIC = re.compile(r'/public/([A-Za-z0-9]{2,12}/[A-Za-z0-9]{4,24})/?')
_GET = re.compile(r'"weblink_get"\s*:\s*\{[^{}]{0,200}?"url"\s*:\s*"(https://[^"\\\s]{8,200})"')
_LIST = re.compile(r'"list"\s*:\s*(\[\{.{0,200000}?\}\])\s*\}', re.S)
_OTHER_SYSTEM = ('.dmg', '.pkg', '.apk', '.ipa')
# Beside the game in a folder, never the game (measured: « #hotline_miami.md5 » next to the installer).
_BESIDE = ('.md5', '.sha1', '.sha256', '.sha512', '.sfv', '.txt', '.nfo', '.url', '.diz')
_SPACES = re.compile(r'[\s_]+')


def _split(url):
    try:
        parts = urllib.parse.urlsplit(str(url or ''))
    except ValueError:
        return None
    if parts.scheme != 'https' or not parts.hostname or parts.username is not None or parts.port not in (None, 443):
        return None
    return parts


def page_kind(url):
    """'appnetica' for `https://appnetica.com/file/<id>`, 'cloud' for a public folder of Mail Cloud, else ''."""
    parts = _split(url)
    host = (parts.hostname or '').casefold().removeprefix('www.') if parts else ''
    if host == APPNETICA and _FILE.fullmatch(parts.path or '') and _GAME.fullmatch(parts.query or ''):
        return 'appnetica'
    if host == CLOUD and _PUBLIC.fullmatch(parts.path or '') and not parts.query:
        return 'cloud'
    return ''


def _storage(url):
    parts = _split(url)
    host = (parts.hostname or '').casefold() if parts else ''
    return bool(host) and host.endswith(STORAGE)


def listing(text, folder):
    """(address of the downloads, [{name, weblink, size}]) read in a public folder's page; the files of that folder only."""
    get, rows = _GET.search(text), _LIST.search(text)
    if not get or not rows or not _storage(get.group(1)):
        raise RuntimeError(tr('Mail Cloud : liste des fichiers introuvable dans la page', 'Mail Cloud: file list not found in the page'))
    try:
        listed = json.loads(rows.group(1))
    except ValueError:
        raise RuntimeError(tr('Mail Cloud : liste des fichiers illisible', 'Mail Cloud: unreadable file list')) from None
    files = []
    for row in listed if isinstance(listed, list) else []:
        if not isinstance(row, dict) or row.get('kind') != 'file':
            continue
        name, link = str(row.get('name') or ''), str(row.get('weblink') or '')
        if not name or link != f'{folder}/{name}' or len(link) > 600:
            continue
        size = row.get('size')
        files.append({'name': name, 'weblink': link, 'size': size if type(size) is int and size > 0 else 0})
    return get.group(1).rstrip('/'), files[:64]


def _saved(name):
    try:
        return safe_filename(name)
    except Exception:
        return ''


def choose(files, filename='', version=''):
    """The file of the folder this method means, or None when a person must choose."""
    if len(files) == 1:
        return files[0]
    files = [row for row in files if not row['name'].casefold().endswith(_BESIDE)] or files
    if len(files) == 1:
        return files[0]
    asked = str(filename or '').casefold()
    # Also under the name the file was saved with — a transfer asks again for each of its files by that name.
    named = [row for row in files if asked and asked in (row['name'].casefold(), _saved(row['name']).casefold())]
    if len(named) == 1:
        return named[0]
    version = str(version or '').strip()
    if re.search(r'\d', version):
        flat = lambda text: _SPACES.sub(' ', str(text).casefold())   # « gog-8(a) (46452) » is written « gog-8(a)_(46452) » in a name
        mark = re.compile(r'(?<![0-9.])' + re.escape(flat(version)) + r'(?![0-9])')
        versioned = [row for row in files if mark.search(flat(row['name']))]
        if len(versioned) == 1:
            return versioned[0]
    here = [row for row in files if not row['name'].casefold().endswith(_OTHER_SYSTEM)]
    return here[0] if len(here) == 1 else None


def resolve_mailcloud(url, *, filename='', version='', session=None):
    """[{url, filename, size_bytes, _hoster_page}] for an Appnetica file address or a public Mail Cloud folder; None otherwise."""
    kind = page_kind(url)
    if not kind:
        return None
    if session is None:
        from .direct_hoster_flows import HosterSession
        session = HosterSession()
    page = str(url)
    if kind == 'appnetica':
        try:
            status, headers, _text = session.request(page, headers={'Accept': 'text/html'})
        except Exception as exc:
            raise RuntimeError(tr(f'Appnetica : page inaccessible ({exc})', f'Appnetica: page unreachable ({exc})')) from exc
        target = urllib.parse.urljoin(page, headers.get('location', '').strip()) if status in (301, 302, 303, 307, 308) else ''
        if status == 404:
            raise RuntimeError(tr('Appnetica : fichier introuvable ou supprimé', 'Appnetica: file not found or deleted'))
        if page_kind(target) != 'cloud':
            raise RuntimeError(tr('Appnetica : cette adresse ne mène pas à un dossier Mail Cloud', 'Appnetica: this address does not lead to a Mail Cloud folder') if target else tr(f'Appnetica : page indisponible (HTTP {status})', f'Appnetica: page unavailable (HTTP {status})'))
        cloud = target
    else:
        cloud = page
    folder = _PUBLIC.fullmatch(urllib.parse.urlsplit(cloud).path).group(1)
    try:
        status, _headers, text = session.request(cloud, headers={'Accept': 'text/html'}, max_bytes=MAX_PAGE)
    except Exception as exc:
        raise RuntimeError(tr(f'Mail Cloud : dossier inaccessible ({exc})', f'Mail Cloud: folder unreachable ({exc})')) from exc
    if status == 404:
        raise RuntimeError(tr('Mail Cloud : dossier introuvable ou supprimé', 'Mail Cloud: folder not found or deleted'))
    if not 200 <= status < 300:
        raise RuntimeError(tr(f'Mail Cloud : dossier indisponible (HTTP {status})', f'Mail Cloud: folder unavailable (HTTP {status})'))
    get, files = listing(text, folder)
    if not files:
        raise RuntimeError(tr('Mail Cloud : ce dossier ne liste aucun fichier', 'Mail Cloud: this folder lists no file'))
    row = choose(files, filename, version)
    if row is None:
        # A GOG installer in several files — the game's own program and its slices, the extensions left aside.
        from .hoster_installer_set import installer_set, linux_installer   # GOG's Linux installers beside the macOS ones
        kept = [item for item in files if not item['name'].casefold().endswith(_BESIDE)]
        wanted = installer_set(kept) or linux_installer(kept)
        if not wanted:
            names = ', '.join(item['name'] for item in files[:4])
            raise RuntimeError(tr(f'Mail Cloud : ce dossier contient plusieurs fichiers ({names}) — utiliser « QR téléphone » pour choisir', f'Mail Cloud: this folder holds several files ({names}) — use “Phone QR” to choose'))
    else:
        wanted = [row]
    return [_part(session, get, page, item) for item in wanted]


def _part(session, get, page, row):
    """One file of the folder as a download: where the storage serves it now, under the name the folder gives it."""
    asked = get + '/' + urllib.parse.quote(row['weblink'], safe='/')
    try:
        status, headers, _text = session.request(asked, headers={'Range': 'bytes=0-0'}, max_bytes=1024)
    except Exception as exc:
        raise RuntimeError(tr(f'Mail Cloud : fichier inaccessible ({exc})', f'Mail Cloud: file unreachable ({exc})')) from exc
    direct = urllib.parse.urljoin(asked, headers.get('location', '').strip()) if status in (301, 302, 303, 307, 308) else asked if status in (200, 206) else ''
    if status == 404:
        raise RuntimeError(tr('Mail Cloud : fichier introuvable ou supprimé', 'Mail Cloud: file not found or deleted'))
    if not direct:
        raise RuntimeError(tr(f'Mail Cloud : fichier indisponible (HTTP {status})', f'Mail Cloud: file unavailable (HTTP {status})'))
    if not _storage(direct):
        raise RuntimeError(tr('Mail Cloud : cible de téléchargement hors domaine refusée', 'Mail Cloud: download target outside the domain refused'))
    ensure_public_https_target(direct)
    name = _saved(row['name']) or 'mailcloud.bin'
    from .direct_hoster_flows import UA
    # The storage answers 403 to a client that does not say who it is (measured: curl, urllib and aria2 by their own
    # names) and serves the name GameDeck's own requests carry: the download says it too.
    part = {'url': direct, 'filename': name, '_hoster_page': page, '_headers': {'User-Agent': UA}}
    if row['size']:
        part['size_bytes'] = row['size']
    return part
