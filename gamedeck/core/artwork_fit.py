"""GameDeck's own Steam shortcuts whose pictures the repair pass checks, and the icon each one is missing.

Covers stretched as heroes, blurred store backgrounds as heroes, Unreal Tournament drawn as text only and no icon on any
of GameDeck's shortcuts were seen on a console. The pass looks only at shortcuts GameDeck made — a Catalog launcher or a
launcher association — never at another plugin's or at one the player added. Every Steam game it names comes from
GameDeck's own records, never from the caller."""
import json
import os
import re
import urllib.parse
from pathlib import Path

from .steam_artwork_presence import account_shortcuts
from .steam_capsule import steam_official_appid

CATALOG = re.compile(r'/gamedeck/launchers/catalog-(gd-[0-9a-f]{8,40})\.sh\b')
COMMUNITY = re.compile(r'/gamedeck/launchers/(community-[0-9a-f]{24})\.sh\b')
# The Steam game whose official pictures a standalone client's content wears (the same game, freely reinstalled).
STANDALONE_STEAM = {'oldunreal:ut99': 13240, 'oldunreal:ut2004': 13230}
ICON_API = 'https://api.steampowered.com/IStoreBrowseService/GetItems/v1/'
ICON_URL = 'https://cdn.akamai.steamstatic.com/steamcommunity/public/images/apps/{aid}/{hash}.jpg'
MAX = 256


def _icon_set(record):
    icon = str((record or {}).get('icon') or '').strip().strip('"')
    try:
        return bool(icon) and Path(icon).is_file()
    except OSError:
        return False


def _catalog_appid(app, catalog_id):
    try:
        entry = app.catalog.get(catalog_id)
    except Exception:
        return None, 0
    return (entry, steam_official_appid(entry)) if isinstance(entry, dict) else (None, 0)


def targets(service, account_id):
    """{'catalog': [{id, app_id}], 'community': [{app_id, artwork_from}], 'icons': [{app_id, store_appid}]} for one account."""
    from .community_artwork_source import artwork_from
    app = service.app
    shortcuts = account_shortcuts(app.home, account_id)
    try:
        state = service.cb._state()
    except Exception:
        state = {}
    catalog, community, icons = [], [], []
    for app_id, record in sorted(shortcuts.items()):
        if not 0x80000000 <= app_id <= 0xffffffff or len(catalog) + len(community) >= MAX: continue
        exe, aid = str(record.get('exe') or ''), 0
        found = CATALOG.search(exe)
        if found:
            entry, aid = _catalog_appid(app, found.group(1))
            if not entry or entry.get('steam_appid') != app_id: continue
            catalog.append({'id': found.group(1), 'app_id': app_id})
        else:
            found = COMMUNITY.search(exe)
            saved = state.get(found.group(1)) if found and isinstance(state, dict) else None
            if not isinstance(saved, dict): continue
            mine = (saved.get('shortcuts') if isinstance(saved.get('shortcuts'), dict) else {}).get(str(account_id))
            if mine != app_id: continue
            if saved.get('standalone') is True:
                aid = STANDALONE_STEAM.get(str(saved.get('content') or ''), 0)
            else:
                source = artwork_from(service, saved).get('artwork_from') or {}
                if source: community.append({'app_id': app_id, 'artwork_from': source})
                _, aid = _catalog_appid(app, source.get('catalog_id')) if source else (None, 0)
        if aid and not _icon_set(record):
            icons.append({'app_id': app_id, 'store_appid': aid})
    return {'ok': True, 'catalog': catalog, 'community': community, 'icons': icons}


def _icon_hash(aid, opener, again=True):
    """(the app the icon belongs to, its hash), or (0, ''). Steam may answer for one app with the element of its game
    (115300, MW3's multiplayer, answers 42680 without an icon): the one element answered for the one app asked is that
    app's, and the game it names is asked once more for its icon."""
    query = {'ids': [{'appid': aid}], 'context': {'language': 'english', 'country_code': 'US'}, 'data_request': {'include_assets': True}}
    with opener(ICON_API + '?' + urllib.parse.urlencode({'input_json': json.dumps(query, separators=(',', ':'))})) as reply:
        doc = json.loads(reply.read(1024 * 1024).decode('utf-8'))
    items = [i for i in (doc.get('response') or {}).get('store_items') or [] if isinstance(i, dict) and type(i.get('appid')) is int and i['appid'] > 0]
    item = next((i for i in items if i['appid'] == aid), items[0] if len(items) == 1 else None)
    value = str(((item or {}).get('assets') or {}).get('community_icon') or '')
    if item and re.fullmatch(r'[0-9a-f]{40}', value):
        return item['appid'], value
    return _icon_hash(item['appid'], opener, False) if item and again and item['appid'] != aid else (0, '')


def shortcut_icon(service, account_id, app_id, opener=None, download=None):
    """The icon file for one of GameDeck's shortcuts that has none: Steam's own icon of its game, kept in GameDeck's folder.
    {'ok': True, 'path': ...} to set, {'ok': True, 'unchanged': True} when one is set, {'ok': False} otherwise."""
    if type(app_id) is not int:
        return {'ok': False, 'error': 'invalid shortcut'}
    wanted = next((row for row in targets(service, account_id)['icons'] if row['app_id'] == app_id), None)
    if wanted is None:
        return {'ok': True, 'unchanged': True}
    aid = wanted['store_appid']
    app = service.app
    folder = Path(app.settings_dir) / 'icons'
    target = folder / f'{aid}.jpg'
    if not (target.is_file() and target.stat().st_size > 0):
        if opener is None:
            import urllib.request
            from .tls_trust import https_context
            opener = lambda url: urllib.request.urlopen(url, timeout=15, context=https_context())
        if download is None:
            from .secure_fetch import download_https
            download = lambda url, path: download_https(url, path, headers={'User-Agent': 'GameDeck/2.2'}, timeout=20, max_bytes=512 * 1024)
        try:
            owner, icon = _icon_hash(aid, opener)
        except Exception:
            return {'ok': False, 'error': 'icon unavailable'}
        if not icon:
            return {'ok': False, 'error': 'no icon'}
        folder.mkdir(parents=True, exist_ok=True)
        part = folder / f'{aid}.jpg.part'
        try:
            download(ICON_URL.format(aid=owner, hash=icon), part)
            with open(part, 'rb') as handle:
                if handle.read(3) != b'\xff\xd8\xff': raise ValueError('not a JPEG')
            os.chmod(part, 0o644)
            user = getattr(app, 'user', None)
            if os.geteuid() == 0 and getattr(user, 'uid', None) is not None:
                os.chown(part, user.uid, user.gid)
            part.replace(target)
        except Exception:
            try: part.unlink()
            except OSError: pass
            return {'ok': False, 'error': 'icon download failed'}
    return {'ok': True, 'path': str(target), 'store_appid': aid}
