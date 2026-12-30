"""Direct links obtained on a phone, for a download method that needs a human step in a browser.

Some hosters only hand a file over after a human action (captcha, countdown, button). GameDeck never
automates that step. The user can do it on a phone instead: a QR code opens a one-shot page on the
local network that lists the hoster pages of the chosen method and takes back the direct links they
gave. The links stay in memory for a few minutes, for that exact method only, and are consumed by the
next installation of it. Nothing is written to disk and no page is fetched on the user's behalf.
"""
import json
import re
import threading
import time
import urllib.parse
from .i18n import tr

TTL, MAX_LINKS, MAX_MIRRORS, MAX_PAGES, MAX_URL = 900.0, 12, 4, 8, 4096
_CONTROL = re.compile(r'[\x00-\x20\x7f"<>\\^`{|}]')
_NAME = re.compile(r'[^A-Za-z0-9._ ()\[\]+-]')
# A name the source itself gave is kept as the automatic route would keep it: only what cannot be a file name goes.
_UNSAFE = re.compile(r'[\x00-\x1f\x7f/\\:*?"<>|]')
_LOCK = threading.Lock()
_HELD = {}


def https(value, limit=MAX_URL):
    """The URL when it is a plain https address without credentials, else ''."""
    raw = value.strip() if isinstance(value, str) else ''
    if not raw or len(raw) > limit or _CONTROL.search(raw):
        return ''
    try:
        parts = urllib.parse.urlsplit(raw)
        parts.port
    except ValueError:
        return ''
    if parts.scheme.casefold() != 'https' or not parts.hostname or parts.username is not None or parts.password is not None:
        return ''
    return raw


def files(variant):
    """Files of a method with the hoster pages that give each one: [(file name, [page urls])], in the source's order."""
    rows = variant if isinstance(variant, dict) else {}
    def urls(values):
        found = []
        for value in values:
            url = https(value.get('url') if isinstance(value, dict) else value)
            if url and url not in found and len(found) < MAX_MIRRORS:
                found.append(url)
        return found
    groups = []
    for part in [part for part in rows.get('resolver_parts') or [] if isinstance(part, dict)][:MAX_LINKS]:
        pages = urls([part.get('url'), *(part.get('uris') or part.get('download_uris') or [])])
        if pages:
            groups.append((_UNSAFE.sub('_', str(part.get('filename') or '')).strip(' .')[:200], pages))
    if not groups:
        pages = urls([*(rows.get('download_uris') or []), rows.get('url')])
        if pages:
            groups.append((_UNSAFE.sub('_', str(rows.get('filename') or '')).strip(' .')[:200], pages))
    return groups


def form_groups(variant, others=()):
    """Files of the method, each with its pages at every hoster of the release — the chosen method's first."""
    groups = files(variant)
    for other in others or ():  # A dead or closed page is common: every hoster of the release is offered.
        extra = files(other)
        if len(extra) == len(groups):
            for (_, pages), (_, more) in zip(groups, extra):
                pages.extend(url for url in more if url not in pages and len(pages) < MAX_PAGES)
    return groups


def form(variant, others=()):
    """Phone page for this method: the pages to open for each file — the same file at the release's other hosters too — and one box for the links."""
    groups = form_groups(variant, others)
    count = len(groups)
    file, other = tr('Fichier', 'File'), tr(' (autre hébergeur)', ' (another file host)')
    links = [(f'{file} {index + 1}{" · " + name if name else ""} · {urllib.parse.urlsplit(url).hostname}{other if order else ""}', url)
             for index, (name, pages) in enumerate(groups) for order, url in enumerate(pages)]
    known = tr('Pour GoFile, PixelDrain, MediaFire, FuckingFast, Rootz, FileKeeper, 1fichier et Buzzheavier, l’adresse de la page du fichier suffit : GameDeck trouve le lien lui-même.',
               'For GoFile, PixelDrain, MediaFire, FuckingFast, Rootz, FileKeeper, 1fichier and Buzzheavier, the address of the file’s page is enough: GameDeck finds the link itself.')
    if count:
        intro = tr('Pour chaque fichier, ouvrir une de ses pages sur ce téléphone, passer l’étape demandée (captcha, compte à rebours, bouton), puis copier '
                   'le lien direct au lieu de télécharger : appui long sur le bouton de téléchargement, « Copier l’adresse du lien ». Coller ici '
                   + ('le lien direct du fichier' if count == 1 else f'un lien direct par fichier ({count} fichiers), dans l’ordre')
                   + ', un par ligne. GameDeck télécharge ensuite depuis la console. Si une page dit que le fichier n’existe plus, essayer un autre hébergeur de la liste. ',
                   'For each file, open one of its pages on this phone, go through the step it asks for (captcha, countdown, button), then copy '
                   'the direct link instead of downloading: long press on the download button, “Copy link address”. Paste here '
                   + ('the file’s direct link' if count == 1 else f'one direct link per file ({count} files), in order')
                   + ', one per line. GameDeck then downloads from the console. If a page says the file no longer exists, try another file host of the list. ')
    else:
        intro = tr('Coller ici le lien direct de chaque fichier, un par ligne. GameDeck télécharge ensuite depuis la console. ',
                   'Paste here the direct link of each file, one per line. GameDeck then downloads from the console. ')
    return {'intro': intro + known, 'links': links, 'actions': [('save', tr('Envoyer à GameDeck', 'Send to GameDeck'))],
            'fields': [('links', tr('Liens directs obtenus (un par ligne)', 'Direct links obtained (one per line)'), 'textarea', 'https://…')]}


def parse(text):
    """Links sent by the phone page: 1 to MAX_LINKS distinct https addresses, or a ValueError naming the problem."""
    raw = text if isinstance(text, str) else ''
    try:
        document = json.loads(raw)
        if isinstance(document, dict):
            raw = str(document.get('links') or '')
    except ValueError:
        pass
    lines = [line.strip() for line in raw.replace('\r', '\n').split('\n') if line.strip()]
    if not lines:
        raise ValueError(tr('Aucun lien reçu : coller le lien direct de chaque fichier, un par ligne.', 'No link received: paste the direct link of each file, one per line.'))
    if len(lines) > MAX_LINKS:
        raise ValueError(tr(f'Trop de liens ({len(lines)}) : {MAX_LINKS} au plus.', f'Too many links ({len(lines)}): {MAX_LINKS} at most.'))
    links = []
    for line in lines:
        url = https(line)
        if not url:
            raise ValueError(tr('Lien refusé : une adresse https complète par ligne, sans identifiants.', 'Link refused: one full https address per line, without credentials.'))
        if url not in links:
            links.append(url)
    return links


def _key(provider, method):
    return str(provider or ''), str(method or '')


def hold(provider, method, links, names=(), clock=time.monotonic):
    with _LOCK:
        now = clock()
        for key in [key for key, row in _HELD.items() if row[0] <= now]:
            _HELD.pop(key, None)
        _HELD[_key(provider, method)] = (now + TTL, list(links), list(names))
    return len(links)


def hold_parts(provider, method, parts, clock=time.monotonic):
    """Keep download parts GameSourceHub resolved after the user answered a CAPTCHA (their own names, headers, expiry)."""
    now = clock()
    ends = [part['_expires_at'] - time.time() for part in parts if isinstance(part.get('_expires_at'), (int, float))]
    life = max(30.0, min([TTL, *ends])) if ends else TTL
    with _LOCK:
        _HELD[_key(provider, method)] = (now + life, [dict(part) for part in parts], None)
    return len(parts)


def pending(provider, method, clock=time.monotonic):
    """How many links wait for this method (0 when none or expired)."""
    with _LOCK:
        expires, links, _ = _HELD.get(_key(provider, method), (0.0, [], []))
        return len(links) if expires > clock() else 0


def receive(provider, method, text, names=()):
    """Pairing callback: validate, hold, and tell the screen how many links arrived (never the links themselves).

    `names` are the method's file names when the source lists them: one link per file is then required."""
    try:
        links = parse(text)
    except ValueError as exc:
        return {'ok': False, 'error': str(exc)}
    if names and len(links) != len(names):
        return {'ok': False, 'error': tr(f'Il faut un lien par fichier : {len(names)} attendu(s), {len(links)} reçu(s).', f'One link per file is needed: {len(names)} expected, {len(links)} received.')}
    return {'ok': True, 'fill': {'count': hold(provider, method, links, names), 'minutes': int(TTL // 60)}}


def _filename(url, index, single):
    name = urllib.parse.unquote(urllib.parse.urlsplit(url).path.rsplit('/', 1)[-1])
    name = _NAME.sub('_', name).strip(' .')[:200]
    if name and re.search(r'\.[A-Za-z0-9]{1,8}$', name):
        return name
    return str(single or '').strip()[:200] or f'telechargement-{index + 1}.bin'


def _page(url, name):
    """A page of a hoster GameDeck resolves itself is passed on as such, carrying the file name the source gave."""
    from .direct_hoster import can_resolve_known_hoster
    if name and '#' not in url and can_resolve_known_hoster(url):
        return url + '#' + urllib.parse.quote(name, safe='')
    return url


def take(provider, method, item, clock=time.monotonic):
    """The method as a ready HTTP download built from the held links, once; None when there are none."""
    with _LOCK:
        expires, links, names = _HELD.pop(_key(provider, method), (0.0, [], []))
    if not links or expires <= clock() or not isinstance(item, dict):
        return None
    if names is None:  # Parts resolved by GameSourceHub: used as they are.
        return _ready(item, links, 'captcha', tr('Lien obtenu après le CAPTCHA résolu sur le téléphone', 'Link obtained after the CAPTCHA solved on the phone'))
    known = _UNSAFE.sub('_', str(item.get('filename') or '')).strip(' .')[:200] if len(links) == 1 else ''
    # The source's own file names when it listed them (one link per file was required); else the link's, else a neutral one.
    named = len(names) == len(links) and all(names)
    parts = [{'url': _page(url, names[index] if named else known), 'filename': names[index] if named else _filename(url, index, known), '_aria2c_ready': True}
             for index, url in enumerate(links)]
    if len({part['filename'].casefold() for part in parts}) != len(parts):
        parts = [{**part, 'filename': f'{index + 1:02d}-{part["filename"]}'} for index, part in enumerate(parts)]
    if len(parts) == 1 and item.get('checksum'):
        parts[0]['checksum'] = item['checksum']
    return _ready(item, parts, 'phone', tr('Liens directs reçus du téléphone', 'Direct links received from the phone'))


def _ready(item, parts, status, reason):
    out = {key: value for key, value in item.items() if key not in ('download_uris', 'resolver_parts', 'resolver', 'mirrors')}
    out.update({'kind': 'http', 'transport': 'http-multipart' if len(parts) > 1 else 'http-resolved', 'url': parts[0]['url'],
                'filename': parts[0]['filename'], 'parts': parts, '_trusted_hoster_resolution': True, 'resolver_status': status,
                'download_readiness': 'ready', 'download_route_reason': reason})
    if all(part.get('content_length') for part in parts):
        out['size_bytes'] = sum(part['content_length'] for part in parts)
    return out


def handed(app, provider, method, item):
    """Install-time hook: the method built from the phone's links when some wait for it, else the item unchanged."""
    ready = take(provider, method, item)
    if ready is None:
        return item
    app.logs.add('info', f"install {method}: {len(ready['parts'])} lien(s) direct(s) reçu(s) du téléphone")
    return ready
