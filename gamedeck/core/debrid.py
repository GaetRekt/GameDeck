"""Debrid services (TorBox, Real-Debrid): a game's torrent fetched over HTTPS from the service when it already holds it.

The key is typed by the user on the phone; GameDeck never reads nor creates an account's credentials, and the feature
stays off until a key is given.

- Off without a key. The key comes from the phone only (pairing, purpose ``debrid``), is written to its own file
  (``debrid.json``, mode 0600, beside settings.json, never in settings.json) and is never given back: not to the interface,
  not to the diagnostic, not to a log. The interface learns the service's name, « clé donnée » and the date it was given.
- A magnet the catalogue offers is first asked of the service. Only a torrent the service ALREADY holds (cached) is used:
  nothing is left to download on the service's side, and nothing is ever waited for there. Its files come back as HTTPS
  links that GameDeck's own direct lane downloads (the same checks, resume, staging and install as a direct release).
- Anything else — no key, service down, not cached, a refused key, files in folders, more than 256 files, a link that is not
  HTTPS — gives ``None``: the install goes on the way it always went (the torrent through qBittorrent). A torrent added on
  the service's side for nothing is taken away again (Real-Debrid).
- No CAPTCHA, no account created, no web page: the services' documented APIs only, with the user's key.
- The service is asked in the background, never while the install's answer waits: the game's
  line appears at once in Téléchargements (« Recherche chez TorBox… »), then becomes a direct download or the torrent as
  before (debrid_lane). The links of a torrent's files are asked four at a time, within 90 s in all; a torrent GameDeck
  created on TorBox and does not use is taken away again — never one the user already had there.
"""
from __future__ import annotations

import copy
import json
import os
import re
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .i18n import tr

PROVIDERS = {
    'torbox': {'name': 'TorBox', 'api': 'https://api.torbox.app/v1/api'},
    'realdebrid': {'name': 'Real-Debrid', 'api': 'https://api.real-debrid.com/rest/1.0'},
}
FILE = 'debrid.json'
MAX_FILES = 256
PARALLEL = 4          # links asked at once
DEADLINE = 90.0       # seconds for a whole resolution
# folders of a repack that are not the game (checksums, a check): left on the service rather than refusing the torrent
SKIPPED_FOLDERS = {'md5'}
_KEY = re.compile(r'^[A-Za-z0-9_.:-]{16,128}$')
_BTIH = re.compile(r'xt=urn:btih:([0-9A-Fa-f]{40}|[A-Za-z2-7]{32})', re.I)


def magnet_hash(uri: str) -> str:
    """The info-hash of a magnet, 40 hex characters in lower case (base32 converted); '' when it has none."""
    m = _BTIH.search(str(uri or ''))
    if not m:
        return ''
    h = m.group(1)
    if len(h) == 32:
        import base64
        try:
            return base64.b32decode(h.upper()).hex()
        except Exception:
            return ''
    return h.lower()


class DebridStore:
    """The service chosen and its key, in their own file; the key never leaves this object but to call the service."""

    def __init__(self, settings_dir):
        self.path = Path(settings_dir) / FILE

    def _read(self) -> dict:
        try:
            doc = json.loads(self.path.read_text(encoding='utf-8'))
            return doc if isinstance(doc, dict) else {}
        except (OSError, ValueError):
            return {}

    def set(self, provider: str, key: str) -> dict:
        provider = str(provider or '').strip().lower().replace('-', '')
        key = str(key or '').strip()
        if provider not in PROVIDERS:
            return {'ok': False, 'error': tr('Service inconnu : TorBox ou Real-Debrid', 'Unknown service: TorBox or Real-Debrid')}
        if not _KEY.fullmatch(key):
            return {'ok': False, 'error': tr(f'Clé {PROVIDERS[provider]["name"]} invalide', f'Invalid {PROVIDERS[provider]["name"]} key')}
        doc = {'provider': provider, 'key': key, 'set_at': int(time.time())}
        tmp = self.path.with_name(FILE + '.tmp')
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, 'w', encoding='utf-8') as out:
                json.dump(doc, out)
            os.replace(tmp, self.path)
            os.chmod(self.path, 0o600)
        except OSError:
            try:
                tmp.unlink()
            except OSError:
                pass
            return {'ok': False, 'error': tr('Clé non enregistrée : dossier du Catalogue non modifiable', 'Key not saved: the Catalog’s folder cannot be written')}
        return {'ok': True, **self.status()}

    def clear(self) -> dict:
        try:
            self.path.unlink()
        except FileNotFoundError:
            pass
        except OSError:
            return {'ok': False, 'error': tr('Clé non retirée', 'Key not removed')}
        return {'ok': True, **self.status()}

    def status(self) -> dict:
        """What the interface may know: the service and that a key was given, never the key."""
        doc = self._read()
        provider = doc.get('provider') if doc.get('provider') in PROVIDERS else ''
        on = bool(provider and _KEY.fullmatch(str(doc.get('key') or '')))
        return {'configured': on, 'provider': provider if on else '', 'name': PROVIDERS[provider]['name'] if on else '',
                'set_at': int(doc.get('set_at') or 0) if on else 0}

    def credentials(self):
        """``(provider, key)`` for a call to the service, or ``(None, None)``: off."""
        doc = self._read()
        provider, key = doc.get('provider'), str(doc.get('key') or '')
        if provider in PROVIDERS and _KEY.fullmatch(key):
            return provider, key
        return None, None


def _https(url: str) -> str:
    try:
        u = urllib.parse.urlsplit(str(url or ''))
    except ValueError:
        return ''
    return url if u.scheme == 'https' and u.hostname and not u.username and not u.password else ''


def _plan(files, name_of, size_of):
    """The files to fetch, flat in the staging folder, or None: a folder that is not the torrent's own (beyond checksums) or
    two files of the same name would not install as the torrent would."""
    kept, seen = [], set()
    for f in files:
        parts = [p for p in str(name_of(f) or '').replace('\\', '/').split('/') if p]
        if not parts:
            return None
        inner = parts[1:] if len(parts) > 1 else parts   # the torrent's own top folder is not kept
        if len(inner) > 1:
            if inner[0].casefold() in SKIPPED_FOLDERS:
                continue
            return None
        name = inner[-1]
        if name.casefold() in seen or name in ('.', '..'):
            return None
        seen.add(name.casefold())
        kept.append((f, name, int(size_of(f) or 0)))
    return kept if 0 < len(kept) <= MAX_FILES else None


class Debrid:
    """Resolution of a magnet into HTTPS parts through the chosen service. ``request(url, method, raw, headers)`` is
    secure_fetch.fetch_json_request's form (a test gives its own); every call is bounded in time."""

    def __init__(self, store: DebridStore, request=None, log=None, timeout=15):
        self.store = store
        self.timeout = timeout
        self.log = log or (lambda *_a, **_k: None)
        if request is None:
            def request(url, method='GET', raw=None, headers=None):
                if method == 'DELETE':
                    return _delete(url, headers or {}, self.timeout)
                from .secure_fetch import fetch_json_request
                return fetch_json_request(url, method=method, raw=raw, headers=headers, timeout=self.timeout, max_bytes=4 * 1024 * 1024)[0]
        self.request = request
        self._stop = lambda: False
        self._deadline = float('inf')

    def _call(self, key, url, method='GET', form=None, body=None):
        self._go_on()
        headers = {'Authorization': 'Bearer ' + key, 'User-Agent': 'GameDeck/2.2'}
        raw = None
        if form is not None:
            raw = urllib.parse.urlencode(form).encode('ascii')
            headers['Content-Type'] = 'application/x-www-form-urlencoded'
        elif body is not None:
            raw = json.dumps(body).encode('utf-8')
            headers['Content-Type'] = 'application/json'
        return self.request(url, method=method, raw=raw, headers=headers)

    def _go_on(self):
        """Stops a resolution the user cancelled or that ran out of time (the torrent then goes as before)."""
        if self._stop():
            raise _Stopped('cancelled')
        if time.monotonic() > self._deadline:
            raise _Stopped('deadline')

    def _links(self, plan, link_of):
        """``link_of(file)`` for every file of the plan, PARALLEL at a time, in the plan's order; None if one fails."""
        with ThreadPoolExecutor(max_workers=max(1, min(PARALLEL, len(plan))), thread_name_prefix='gamedeck-debrid') as pool:
            urls = list(pool.map(lambda entry: link_of(entry[0]), plan))
        if not all(urls):
            return None
        return [{'url': url, 'filename': name, 'size': size} for url, (_f, name, size) in zip(urls, plan)]

    def probe(self, provider: str, key: str) -> bool:
        """Whether the service takes this key, by a call that says nothing of the account (no name, no address read)."""
        provider = str(provider or '').strip().lower().replace('-', '')
        if provider not in PROVIDERS or not _KEY.fullmatch(str(key or '')):
            return False
        api = PROVIDERS[provider]['api']
        try:
            if provider == 'torbox':
                got = self._call(key, f'{api}/torrents/checkcached?hash={"0" * 40}&format=list&list_files=false')
                return isinstance(got, dict) and got.get('success') is not False
            got = self._call(key, f'{api}/torrents/activeCount')
            return isinstance(got, dict) and 'limit' in got
        except Exception:
            return False

    def resolve(self, magnet: str, cancelled=None):
        """``{'service', 'parts': [{'url', 'filename', 'size'}], 'release'}`` when the service holds this torrent, else None.
        ``release()`` takes away what this resolution left on the service when GameDeck does not use it after all.
        ``cancelled()`` is asked between calls; the whole resolution lasts DEADLINE seconds at most."""
        provider, key = self.store.credentials()
        h = magnet_hash(magnet)
        if not provider or not h:
            return None
        run = copy.copy(self)   # its own stop and deadline: two installs may ask the service at once
        run._stop = cancelled or (lambda: False)
        run._deadline = time.monotonic() + DEADLINE
        left = []   # what to take away when the parts are not used
        try:
            parts = run._torbox(key, magnet, h, left) if provider == 'torbox' else run._realdebrid(key, magnet, h, left)
        except Exception as exc:   # the service is down, refuses the key, changed its answer, cancelled, too slow: as before
            self.log('warning', f'debrid {provider}: {type(exc).__name__}')
            parts = None
        if not parts:
            self._release(left)
            return None
        return {'service': PROVIDERS[provider]['name'], 'parts': parts, 'release': lambda: self._release(left)}

    def _release(self, left):
        while left:
            undo = left.pop()
            try:
                undo()
            except Exception as exc:
                self.log('warning', f'debrid cleanup: {type(exc).__name__}')

    # ---- TorBox (api.torbox.app/v1/api) -------------------------------------------------------------------------------
    def _torbox(self, key, magnet, h, left):
        api = PROVIDERS['torbox']['api']
        cached = self._call(key, f'{api}/torrents/checkcached?hash={h}&format=list&list_files=false')
        data = (cached or {}).get('data') if isinstance(cached, dict) else None
        if not (isinstance(data, list) and data) and not (isinstance(data, dict) and data.get(h)):
            return None   # not held by the service: never asked to fetch it
        mine = self._call(key, f'{api}/torrents/mylist?bypass_cache=true')
        rows = (mine or {}).get('data') if isinstance(mine, dict) else None
        if not isinstance(rows, list):
            return None   # the user's list unread: GameDeck could not tell its own torrent from the user's
        had = any(isinstance(r, dict) and str(r.get('hash') or '').lower() == h for r in rows)
        made = self._call(key, f'{api}/torrents/createtorrent', 'POST', {'magnet': magnet, 'seed': '3', 'allow_zip': 'false'})
        tid = ((made or {}).get('data') or {}).get('torrent_id') if isinstance(made, dict) else None
        if not isinstance(tid, int):
            return None
        if not had:   # created by GameDeck: taken away if not used; the user's own torrent never
            left.append(lambda: self.request(f'{api}/torrents/controltorrent', method='POST', raw=json.dumps({'torrent_id': tid, 'operation': 'delete'}).encode('utf-8'),
                                             headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json', 'User-Agent': 'GameDeck/2.2'}))
        info = self._call(key, f'{api}/torrents/mylist?id={tid}&bypass_cache=true')
        row = (info or {}).get('data') if isinstance(info, dict) else None
        if not isinstance(row, dict) or not (row.get('download_finished') or row.get('download_present')):
            return None
        plan = _plan(row.get('files') or [], lambda f: f.get('name') or f.get('short_name'), lambda f: f.get('size'))
        if not plan:
            return None

        def link_of(f):
            link = self._call(key, f'{api}/torrents/requestdl?token={urllib.parse.quote(key)}&torrent_id={tid}&file_id={int(f.get("id"))}&zip_link=false')
            return _https((link or {}).get('data') if isinstance(link, dict) else '')
        return self._links(plan, link_of)

    # ---- Real-Debrid (api.real-debrid.com/rest/1.0) -------------------------------------------------------------------
    def _realdebrid(self, key, magnet, h, left):
        api = PROVIDERS['realdebrid']['api']
        added = self._call(key, f'{api}/torrents/addMagnet', 'POST', {'magnet': magnet})
        tid = (added or {}).get('id') if isinstance(added, dict) else None
        if not isinstance(tid, str) or not re.fullmatch(r'[A-Za-z0-9]{4,64}', tid):
            return None
        # addMagnet always adds a new line on the account: taken away whenever GameDeck does not use it
        left.append(lambda: self.request(f'{api}/torrents/delete/{tid}', method='DELETE', raw=None, headers={'Authorization': 'Bearer ' + key}))
        self._call(key, f'{api}/torrents/selectFiles/{tid}', 'POST', {'files': 'all'})
        info = self._call(key, f'{api}/torrents/info/{tid}')
        if not isinstance(info, dict) or info.get('status') != 'downloaded':
            return None   # not held: Real-Debrid would fetch it; taken away, the torrent goes as before
        files = [f for f in info.get('files') or [] if isinstance(f, dict) and f.get('selected')]
        links = [x for x in info.get('links') or [] if isinstance(x, str)]
        if len(files) != len(links):
            return None
        by = dict(zip((id(f) for f in files), links))
        plan = _plan(files, lambda f: f.get('path'), lambda f: f.get('bytes'))
        if not plan:
            return None

        def link_of(f):
            link = self._call(key, f'{api}/unrestrict/link', 'POST', {'link': by[id(f)]})
            return _https((link or {}).get('download') if isinstance(link, dict) else '')
        return self._links(plan, link_of)


class _Stopped(RuntimeError):
    pass


def _delete(url, headers, timeout):
    """One HTTPS DELETE (Real-Debrid answers 204, no body), certificate checked as every GameDeck call."""
    import ssl
    import urllib.request
    from .secure_fetch import ca_bundle
    if not _https(url):
        return None
    req = urllib.request.Request(url, headers=dict(headers), method='DELETE')
    ctx = ssl.create_default_context(cafile=ca_bundle() or None)
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as response:   # noqa: S310 (https checked above)
        response.read(4096)
    return {}


def wanted(pipeline, item, uri) -> str:
    """The service's name when this magnet is to be asked of it first (a key given, not a repair), else ''."""
    debrid = getattr(pipeline, 'debrid', None)
    if debrid is None or not str(uri or '').lower().startswith('magnet:') or item.get('repair_mode') or not magnet_hash(uri):
        return ''
    try:
        return debrid.store.status().get('name') or ''
    except Exception:
        return ''
