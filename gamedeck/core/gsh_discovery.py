"""Optional GameSourceHub 0.1.199 Discovery bridge.

A remote discovery response is *presentation data*, never an install manifest.
Only a configured GameSourceHub source or an explicit admin HTTPS override is
queried. The local catalogue remains authoritative for installs and updates.
"""
from __future__ import annotations

from collections import OrderedDict
from copy import deepcopy
import hashlib
import os
import threading
import time
from urllib.parse import quote, urlencode, urljoin, urlsplit, urlunsplit

from .secure_fetch import fetch_json
from .gsh_api_diagnostics import traced_fetch, operation
from .runtime_metrics import count, span, observed
from .gsh_metadata_batch import clean_ids, normalize_batch
from .gsh_media_failure import classify_media_failure
from . import gsh_store_contract as store_contract
from .genre_names import genres as genres_only
from .company_names import whole_companies
from .gsh_execution_context import scope_supported, project_execution, valid_pc_result
from ..providers.manager_shared import GSH_CLIENT_HEADERS
from .i18n import tr

MAX_ITEMS = 36
_CACHE_LIMIT = 80
_CACHE: OrderedDict[tuple[str, str], tuple[float, dict]] = OrderedDict()
_LOCK = threading.RLock()
_INFLIGHT: dict[tuple[str, str], dict] = {}
# A failing metadata service must not cause a 5-second timeout per opened card.
_METADATA_RETRY_AFTER: dict[tuple[str, str], float] = {}
# Negative cache applies only to Discovery capabilities: do not retry an absent
# route every time the user opens the Store, but honour explicit refresh.
_CAPABILITIES_RETRY_AFTER: dict[tuple[str, str], float] = {}
_CACHE_TTL = {'capabilities': 1800, 'home': 300, 'facets': 600, 'games': 120, 'metadata': 900}
_VALID_KINDS = {'capabilities', 'home', 'facets', 'games', 'metadata'}
_VALID_SORTS = {'recent', 'newest', 'popular', 'rating', 'title', 'updated', 'relevance', 'random'}


_CACHE_TTL.update(store_contract.TTL)
_VALID_KINDS.update(store_contract.KINDS)


def _fetch_observed(url, *, kind='capabilities', **kwargs):
    with span('discovery.'+kind+'.http'):
        return traced_fetch(fetch_json, url, phase='discovery', **kwargs)


def _valid_https(url):
    if not isinstance(url, str) or len(url) > 2048 or any(ord(c) <= 32 or ord(c) == 127 for c in url):
        return False
    try:
        p = urlsplit(url)
        return p.scheme == 'https' and bool(p.hostname) and p.username is None and p.password is None
    except ValueError:
        return False


def _root_from_provider(provider_url):
    """GameSourceHub root behind a catalogue served by GameSourceHub itself.

    A catalogue fetched from GameSourceHub's own route
    ``/download/exports/unified/catalog.index.json`` gave the root
    ``…/download/exports`` and the request ``…/download/exports/api/discovery/…``
    (GameSourceHub 404). A Gitea/GitHub raw URL is not GameSourceHub at all and
    no longer yields a made-up Discovery URL on the forge.
    """
    if not _valid_https(provider_url):
        return ''
    p = urlsplit(provider_url)
    path = p.path
    pos = path.find('/download/exports/unified/')
    if pos < 0:
        if '/raw/' in path or p.hostname in {'raw.githubusercontent.com', 'github.com'}:
            return ''
        pos = path.find('/unified/')
        if pos < 0 and not path.endswith(('/catalog.json', '/catalog.index.json')):
            return ''
    prefix = path[:pos] if pos >= 0 else ''
    return urlunsplit(('https', p.netloc, prefix.rstrip('/') + '/api/discovery/', '', ''))


def _api_from_service(url):
    if not _valid_https(url): return ''
    p = urlsplit(url)
    path = (p.path or '').rstrip('/')
    for suffix in ('/api/discovery/bootstrap', '/api/discovery/collections', '/api/discovery/revision', '/api/media/discovery/metadata', '/api/media/discovery/capabilities', '/api/media/discovery',
                   '/api/discovery/metadata', '/api/discovery/capabilities', '/api/discovery', '/api/media',
                   '/api/download-resolver/resolve', '/api/download-resolver/capabilities'):
        if path.endswith(suffix):
            path = path[:-len(suffix)]
            break
    return urlunsplit(('https', p.netloc, path + '/api/discovery/', '', ''))


def _root(discovery_base):
    return discovery_base[:-len('/api/discovery/')] if discovery_base.endswith('/api/discovery/') else ''


def discovery_candidates(app):
    """Ordered, unique GameSourceHub roots: ``[(source, root), …]`` (no trailing slash).

    Every root GameDeck knows is a candidate instead of only the first one, so
    a wrong announcement or reverse-proxy rule on one of them is not fatal.
    """
    out = []
    def add(source, discovery_base):
        root = _root(discovery_base or '')
        if root and all(root != known for _, known in out):
            out.append((source, root))
    override = os.environ.get('GAMEDECK_GSH_DISCOVERY_URL', '').strip()
    if override:
        if not _valid_https(override):
            return []
        parts = urlsplit(override)
        base = urlunsplit((parts.scheme, parts.netloc, parts.path.rstrip('/') + '/', '', ''))
        add('override', _api_from_service(override) if parts.path.rstrip('/').endswith('/api/discovery/bootstrap') else base if base.endswith('/api/discovery/') else base + 'api/discovery/')
        return out
    try:configured = str(app.settings.get().get('gsh_discovery_url') or '').strip()
    except (AttributeError,TypeError,ValueError,OSError):configured = ''
    if configured:
        add('override', _api_from_service(configured))
        return out
    providers = getattr(app, 'providers', None)
    if providers is None:
        return []
    saved_services = None
    for row in providers._rows():
        if not isinstance(row, dict) or row.get('enabled') is False or row.get('type') != 'manifest':
            continue
        url = str(row.get('url') or '')
        label = (str(row.get('id') or '') + ' ' + str(row.get('name') or '')).casefold()
        # Do not probe arbitrary community feeds, even when configured as manifest.
        provider = getattr(providers, 'providers', {}).get(row.get('id'))
        meta = getattr(provider, '_meta', {}) if provider is not None else {}
        schema = getattr(provider, '_schema', None)
        # Provider rows are deliberately not reloaded from the remote feed at
        # startup. Reuse only announcements saved for the exact enabled source.
        if provider is not None and schema is None:
            if saved_services is None:
                try:
                    info = app.catalog.info()
                    saved_services = info.get('providers', {}) if isinstance(info, dict) else {}
                except Exception:
                    saved_services = {}
            saved = saved_services.get(row.get('id')) if isinstance(saved_services, dict) else None
            snapshot = saved.get('discovery_snapshot') if isinstance(saved, dict) else None
            if (isinstance(snapshot, dict) and snapshot.get('source_sha256') == hashlib.sha256(url.encode()).hexdigest()
                    and snapshot.get('manifest_schema') in {'gamesourcehub-index-v1', 'gamesourcehub-manifest-v1'}):
                schema, meta = snapshot['manifest_schema'], snapshot
        is_gsh = (schema in {'gamesourcehub-index-v1', 'gamesourcehub-manifest-v1'} or
                  'gamesource' in label or '/unified/catalog' in urlsplit(url).path)
        if not is_gsh:
            continue
        meta = meta if isinstance(meta, dict) else {}
        discovery = meta.get('discovery_service') if isinstance(meta.get('discovery_service'), dict) else {}
        media = meta.get('media_service') if isinstance(meta.get('media_service'), dict) else {}
        add('announced', _api_from_service(discovery.get('base_url')))
        add('media', _api_from_service(media.get('base_url')))
        add('resolver', _api_from_service(row.get('resolver_url')))
        add('provider', _root_from_provider(url))
    return out


def discovery_url(app):
    """First candidate (compatibility for callers that only test availability)."""
    candidates = discovery_candidates(app)
    return candidates[0][1] + '/api/discovery/' if candidates else ''


# The same API is tried under GameSourceHub 0.1.218's media-prefix alias when a
# reverse proxy answers /api/discovery/ itself (it forwards only /api/media/).
_FORMS = (('discovery', '/api/discovery/'), ('media-alias', '/api/media/discovery/'))
_ROUTES: dict[tuple, tuple[float, str, str, str]] = {}
_ROUTE_LOCK = threading.Lock()
_LAST_FAILURE: dict = {}
# GameSourceHub's sort names. An earlier version sent recent/popular/rating/title/random
# as is: every one was refused (HTTP 400) and « Explorer les jeux » never had a page.
_GSH_SORTS = {'recent': 'recently_added', 'updated': 'recently_added', 'newest': 'new_releases',
              'popular': 'recommended', 'relevance': 'recommended', 'rating': 'top_rated',
              'title': 'alphabetical', 'random': 'random'}
_SESSION_SEED = (int(time.time()) // 3600) % 2_000_000_000 + 1



def _params(kind, opts):
    opts = opts if isinstance(opts, dict) else {}
    if kind in {'capabilities', 'home', 'collections', 'revision', 'detail'}:
        return {}
    if kind == 'metadata':
        values = clean_ids(opts.get('ids'))
        return {'ids': ','.join(values)} if values else {}
    if kind == 'facets':
        choice = str(opts.get('kind') or 'genre').strip().lower()
        return {'kind': choice if choice in {'genre', 'source', 'platform'} else 'genre'}
    params = {}
    # GameSourceHub reads ``q`` (``search`` was ignored: every search showed the
    # whole catalogue). Similar games use their own route, see query_discovery.
    for src, target in (('search', 'q'), ('genre', 'genre'), ('source', 'source'),
                        ('platform', 'platform'), ('sort', 'sort')):
        value = str(opts.get(src) or '').strip()[:100]
        if value and value.lower() != 'all' and all(ord(ch) >= 32 for ch in value):
            if src == 'sort':
                if value not in _VALID_SORTS:
                    continue
                value = _GSH_SORTS.get(value, value)
            params[target] = value
    if params.get('sort') == 'random':
        try: seed = int(opts.get('seed') or 0)
        except (ValueError, TypeError, OverflowError): seed = 0
        params['seed'] = seed if 0 < seed < 2**31 else _SESSION_SEED
    try: page = max(0, min(int(opts.get('page', 0)), 10000))
    except (ValueError, TypeError, OverflowError): page = 0
    try: limit = max(1, min(int(opts.get('limit', MAX_ITEMS)), MAX_ITEMS))
    except (ValueError, TypeError, OverflowError): limit = MAX_ITEMS
    params.update({'page': page + 1, 'limit': limit, 'offset': page * limit})
    return params


def _similar_seed(opts):
    value = str((opts or {}).get('similar_to') or '').strip()[:180] if isinstance(opts, dict) else ''
    return value if value and all(32 <= ord(ch) != 127 for ch in value) else ''


def _https_image(value, origin=""):
    if isinstance(value, dict):
        value = (value.get('url') or value.get('src') or value.get('href') or value.get('assetUrl') or
                 value.get('asset_url') or value.get('path'))
    if isinstance(value, str) and value.startswith('/') and not value.startswith('//') and _valid_https(origin):
        # GameSourceHub can be served behind /proxy/. API-relative media URLs
        # must retain that prefix; do not rewrite arbitrary external URLs.
        if value.startswith('/api/') and urlsplit(origin).path not in ('', '/'):
            value = origin.rstrip('/') + value
        else:
            value = urljoin(origin, value)
    return str(value)[:2048] if _valid_https(value) else ''


def _strings(value, limit=8, length=90):
    """Render only human-readable labels; never leak nested raw metadata to UI."""
    if isinstance(value, str):
        value = [value]
    if isinstance(value, dict):
        value = [value] if any(k in value for k in ('name', 'title', 'label', 'value')) else list(value.keys())
    if not isinstance(value, list):
        return []
    out = []
    for item in value[:limit * 3]:
        if isinstance(item, dict):
            item = item.get('name') or item.get('title') or item.get('label') or item.get('value')
        if isinstance(item, str):
            label = item.strip()[:length]
            if label and label not in out:
                out.append(label)
        if len(out) >= limit:
            break
    return out


def _game(row, origin=""):
    if not isinstance(row, dict):
        return None
    ids = row.get('external_ids') if isinstance(row.get('external_ids'), dict) else {}
    # GameSourceHub's /metadata rows only carry ``display_title`` (no ``title``):
    # every metadata row was dropped, so no published description/genre ever reached GameDeck.
    name = str(row.get('title') or row.get('name') or row.get('canonical_title') or row.get('display_title') or '').strip()[:240]
    gid = str(row.get('canonical_game_id') or row.get('canonical_id') or row.get('catalog_id') or row.get('id') or '').strip()[:180]
    if not name or not (gid or row.get('steam_appid') or ids.get('steam_appid')):
        return None
    try: appid = int(row.get('store_appid') or row.get('steam_appid') or ids.get('steam_appid') or 0)
    except (ValueError, TypeError, OverflowError): appid = 0
    if not 0 < appid < 0x80000000: appid = 0
    from .artwork_roles import project_artwork
    art = project_artwork(row, lambda value: _https_image(value, origin))
    meta = row.get('metadata') if isinstance(row.get('metadata'), dict) else {}
    enrichment = row.get('enrichment') if isinstance(row.get('enrichment'), dict) else {}
    igdb = row.get('igdb') if isinstance(row.get('igdb'), dict) else {}
    def field(*names):
        return next((obj[key] for obj in (row, enrichment, meta, igdb) for key in names if obj.get(key)), None)
    genres = genres_only(_strings(field('genres', 'genre'), 16, 55), 8)
    try: sources = max(0, min(100000, int(field('source_count', 'release_count') or 0)))
    except (ValueError, TypeError, OverflowError): sources = 0
    raw_sources = row.get('sources') if isinstance(row.get('sources'), list) else []
    providers = _strings(field('providers', 'source_names'), 8, 50)
    for release in raw_sources[:12]:
        if isinstance(release, dict):
            provider = release.get('provider') or release.get('source')
            if isinstance(provider, str) and provider[:50] not in providers:
                providers.append(provider[:50])
    if not sources and raw_sources: sources = len(raw_sources)
    desc = field('description', 'summary', 'short_description', 'storyline')
    desc = str(desc).strip()[:3500] if isinstance(desc, str) else ''
    shot_values = field('screenshots', 'gallery', 'artworks')
    shots = []
    for image in shot_values[:12] if isinstance(shot_values, list) else []:
        img = _https_image(image, origin)
        if img and img not in shots: shots.append(img)
        if len(shots) >= 6: break
    raw_rating = field('total_rating', 'aggregated_rating', 'rating', 'score')
    try: rating = max(0.0, min(100.0, float(raw_rating))) if raw_rating is not None else 0.0
    except (TypeError, ValueError, OverflowError): rating = 0.0
    return {**project_execution(row), 'id': gid or 'steam:' + str(appid), 'title': name, 'store_appid': appid,
            'artwork': {'cover':'','header':'','hero':'',**art}, 'artwork_meta': art.metadata, 'genres': genres, 'source_count': sources,
            'providers': providers[:8], 'installed': False, 'installed_game_id': '', 'stale': False,
            'update_available': False, 'identity_unreliable': bool(row.get('identity_ambiguous')),
            'description': desc, 'release_date': str(field('first_release_date', 'release_date', 'released') or '')[:70],
            'developers': whole_companies(_strings(field('developers', 'developer'), 6)),
            'publishers': whole_companies(_strings(field('publishers', 'publisher'), 6)),
            'platforms': _strings(field('platforms', 'platform'), 10),
            'game_modes': _strings(field('game_modes', 'modes'), 8),
            'themes': _strings(field('themes'), 8), 'screenshots': shots, 'rating': rating,
            'franchises': _strings(field('franchises', 'franchise'), 6),
            'collections': _strings(field('collections', 'collection'), 6),
            'player_perspectives': _strings(field('player_perspectives'), 6),
            'coop': field('coop', 'cooperative') is True,
            'multiplayer': field('multiplayer') is True,
            **_adult(name, genres, field)}



def _adult(name, genres, field):
    """``{'adult': True}`` for a card of the online catalog that is adult content by its data."""
    from .adult_content import adult_content
    row = {'title': name, 'genres': genres, 'themes': _strings(field('themes'), 16), 'tags': _strings(field('tags'), 32),
           'content_descriptors': field('content_descriptors')}
    return {'adult': True} if adult_content(row) else {}

def _items(value, origin=""):

    if not isinstance(value, list): return []
    return [item for row in value[:MAX_ITEMS] if (item := _game(row, origin)) is not None]


def _normalize(kind, doc, origin="", offset=0, limit=MAX_ITEMS, facet_kind="genre", requested_ids=""):
    if not isinstance(doc, (dict, list)):
        return {'ok': False, 'error': tr('Réponse du catalogue en ligne illisible', 'The online catalog’s answer cannot be read')}
    if isinstance(doc, dict) and doc.get('ok') is False:
        # Error strings from the remote server can contain signed URLs, tokens
        # or internal hostnames. Never return them to the Decky UI/diagnostics.
        return {'ok': False, 'error': tr('Le catalogue en ligne a refusé la demande', 'The online catalog refused the request')}
    if isinstance(doc, dict) and isinstance(doc.get('data'), (dict, list)):
        doc = doc['data']
    if kind in store_contract.KINDS:
        return store_contract.normalize(kind, doc, origin, _game, _items, offset, limit)
    if kind == 'metadata':
        return normalize_batch(doc, str(requested_ids or '').split(','), origin, _game)
    if kind == 'capabilities':
        if isinstance(doc, dict) and doc.get('available') is False:
            return {'ok': False, 'error': tr('Le catalogue en ligne est éteint pour le moment', 'The online catalog is turned off for now')}
        return {**store_contract.capabilities(doc if isinstance(doc, dict) else {}), 'ok': True, 'available': True, 'version': str(doc.get('serverVersion') or doc.get('version') or '')[:40] if isinstance(doc, dict) else '',
                'capabilities': [str(x)[:40] for x in (doc.get('features') or [])[:20]] if isinstance(doc, dict) and isinstance(doc.get('features'), list) else []}
    if kind == 'facets':
        root = doc if isinstance(doc, dict) else {'items': doc}
        # The requested dimension must win: a combined facets response otherwise
        # fed genres into the Source/Platform buttons and produced empty pages.
        keys = (facet_kind, {'genre': 'genres', 'source': 'sources', 'platform': 'platforms'}.get(facet_kind, 'genres'))
        candidates = [root.get('facets'), root.get('items'), root.get('values'), root]
        records = []
        for candidate in candidates:
            if isinstance(candidate, dict):
                found = next((candidate[k] for k in keys if k in candidate), None)
                if found is None and candidate is root and 'values' in root:
                    found = root['values']
                candidate = found
            if isinstance(candidate, dict):
                records = [{'name': k, 'count': v if isinstance(v, (int, float)) else (v.get('count') if isinstance(v, dict) else None)} for k, v in candidate.items()]
            elif isinstance(candidate, list):
                records = candidate
            if records: break
        values = []
        counts = {}
        for entry in records[:80]:
            label = (entry.get('name') or entry.get('value') or entry.get('label') or entry.get('key') or entry.get('slug')) if isinstance(entry, dict) else entry
            if isinstance(label, str):
                label = label.strip()[:80]
                if label and label not in values:
                    values.append(label)
                    raw_count = entry.get('count', entry.get('total')) if isinstance(entry, dict) else None
                    if isinstance(raw_count, (int, float)) and not isinstance(raw_count, bool) and 0 <= raw_count <= 10_000_000:
                        counts[label] = int(raw_count)
        return {'ok': True, 'values': values, 'counts': counts}
    if kind == 'games':
        root = doc if isinstance(doc, dict) else {'items': doc}
        rows = root.get('items') or root.get('games') or root.get('results') or []
        if isinstance(rows, dict): rows = rows.get('items') or []
        items = _items(rows, origin)
        paging = root.get('pagination') if isinstance(root.get('pagination'), dict) else {}
        total_raw = next((v for v in (root.get('total'), root.get('total_count'), paging.get('total')) if v is not None), None)
        try: total = max(0, int(total_raw)) if total_raw is not None else None
        except (ValueError, TypeError, OverflowError): total = None
        try: offset = max(0, int(offset))
        except (ValueError, TypeError, OverflowError): offset = 0
        try: limit = max(1, min(MAX_ITEMS, int(limit)))
        except (ValueError, TypeError, OverflowError): limit = MAX_ITEMS
        if isinstance(root.get('has_more'), bool):
            has_more = root['has_more']
        elif isinstance(paging.get('has_more'), bool):
            has_more = paging['has_more']
        elif root.get('next') is not None or paging.get('next') is not None:
            has_more = bool(root.get('next') or paging.get('next'))
        elif total is not None:
            has_more = offset + len(items) < total
        else:
            has_more = len(items) >= limit
        # If upstream only publishes a page (no count), expose enough total for
        # next-page navigation without pretending the full catalogue was counted.
        displayed_total = total if total is not None else offset + len(items) + int(has_more)
        return {'ok': True, 'items': items, 'total': displayed_total,
                'has_more': has_more}
    root = doc if isinstance(doc, dict) else {'sections': doc}
    sections = root.get('sections') or root.get('shelves') or root.get('rows') or []
    if isinstance(sections, dict): sections = [{'title': k, 'items': v} for k, v in sections.items()]
    result = []
    seen_ids = set()
    for section in sections[:12] if isinstance(sections, list) else []:
        if not isinstance(section, dict): continue
        title = str(section.get('title') or section.get('name') or section.get('label') or '')[:90]
        entries = section.get('items') or section.get('games') or section.get('results') or []
        if isinstance(entries, dict): entries = entries.get('items') or []
        if title and entries:
            unique = []
            for item in _items(entries, origin):
                ident = 'steam:' + str(item['store_appid']) if item['store_appid'] else item['title'].strip().casefold()
                if ident not in seen_ids:
                    unique.append(item); seen_ids.add(ident)
                if len(unique) >= 12: break
            if unique: result.append({'title': title, 'items': unique})
    return {'ok': True, 'sections': result}


def _safe_discovery_failure(exc):
    """Classify remote failures without echoing host names, signed URLs or tokens."""
    reason, code, _ = classify_media_failure(exc)
    if reason == 'access':
        hint = tr('Accès Discovery refusé : vérifier GSH_PUBLIC_DISCOVERY et le jeton du serveur', 'Discovery access refused: check GSH_PUBLIC_DISCOVERY and the server token')
    elif reason == 'missing':
        hint = tr('Route API Discovery introuvable : vérifier la version GameSourceHub et le reverse proxy', 'Discovery API route not found: check the GameSourceHub version and the reverse proxy')
    elif reason == 'upstream':
        hint = tr('GameSourceHub / reverse proxy en erreur HTTP 5xx', 'GameSourceHub / reverse proxy in HTTP 5xx error')
    elif reason == 'tls':
        hint = tr('Connexion HTTPS Discovery : certificat TLS non vérifié', 'Discovery HTTPS connection: TLS certificate not verified')
    elif reason == 'dns':
        hint = tr('Connexion Discovery : résolution DNS impossible', 'Discovery connection: DNS resolution impossible')
    elif reason == 'timeout':
        hint = tr('Connexion au catalogue en ligne : délai dépassé', 'Online catalog connection: timed out')
    elif reason == 'invalid-json':
        hint = tr('Découverte n’a pas renvoyé de données lisibles : vérifier la connexion et le relais', 'Discover sent nothing readable: check the connection and the relay')
    elif reason == 'connection':
        hint = tr('Connexion Discovery refusée par le serveur', 'Discovery connection refused by the server')
    else:
        hint = tr('GameSourceHub Discovery inaccessible : vérifier l’API et le reverse proxy', 'GameSourceHub Discovery unreachable: check the API and the reverse proxy')
    return {'ok': False, 'fallback': True, 'error': hint,
            'failure_reason': reason, 'http_status': code}


def _who_answered(exc):
    """Did GameSourceHub answer, or something in front of it?

    GameSourceHub ≥ 0.1.218 marks every response (``X-GameSourceHub``); Discovery
    responses carry ``X-GSH-Discovery-Schema`` since 0.1.199; older servers are uvicorn
    with FastAPI's JSON ``{"detail": …}``. Only enum values leave this function.
    """
    headers = getattr(exc, 'headers', None)
    get = (lambda name: str(headers.get(name) or '')) if headers is not None and hasattr(headers, 'get') else (lambda name: '')
    if not getattr(exc, 'code', None) or headers is None:
        return 'none', ''
    body = b''
    try:
        reader = getattr(exc, 'read', None)
        body = reader(600) if callable(reader) else b''
    except Exception:
        body = b''
    text = body.decode('utf-8', 'replace').strip() if isinstance(body, bytes) else ''
    server = get('Server').casefold()
    if get('X-GameSourceHub') or get('X-GSH-Discovery-Schema'):
        return 'gamesourcehub', ''
    if 'uvicorn' in server or (text.startswith('{"detail"') and 'json' in get('Content-Type').casefold()):
        return 'gamesourcehub', ''
    for marker, kind in (('cloudflare', 'cloudflare'), ('openresty', 'nginx'), ('nginx', 'nginx'),
                         ('caddy', 'caddy'), ('apache', 'apache'), ('traefik', 'traefik')):
        if marker in server or marker in text.casefold()[:600]:
            return 'proxy', kind
    if text.startswith('404 page not found'):
        return 'proxy', 'traefik'   # Traefik's default answer, no Server header
    if server or '<html' in text.casefold()[:200]:
        return 'proxy', 'other'
    return 'unknown', ''


def _where(url):
    """The fixed API route only: never the host nor a path prefix (they can hold secrets)."""
    path = urlsplit(url).path
    for marker in ('/api/media/discovery/', '/api/discovery/'):
        pos = path.find(marker)
        if pos >= 0:
            return path[pos:pos + len(marker)] + path[pos + len(marker):].split('/', 1)[0]
    return '/api/discovery/'


def _failure(exc, url, source, form):
    info = _safe_discovery_failure(exc)
    who, proxy = _who_answered(exc)
    info.update({'answered_by': who, 'proxy_kind': proxy, 'base_source': source, 'route': form, 'where': _where(url)})
    return info


_PROXY_NAMES = {'nginx': 'nginx', 'traefik': 'Traefik/Pangolin', 'caddy': 'Caddy', 'apache': 'Apache',
                'cloudflare': 'Cloudflare', 'other': 'le reverse proxy'}


def _explain(failures):
    """One actionable French message from the attempts (shown on this device only)."""
    if not failures:
        return {'ok': False, 'fallback': True, 'error': tr('Le catalogue en ligne ne répond pas', 'The online catalog is not answering')}
    first = failures[0]
    code = int(first.get('http_status') or 0)
    if first.get('answered_by') == 'proxy' and code:
        name = _PROXY_NAMES.get(first.get('proxy_kind') or 'other', 'le reverse proxy')
        name = tr(name, 'the reverse proxy') if name == 'le reverse proxy' else name
        if first.get('failure_reason') == 'access':
            return {**_explain_access(first, name), 'attempts': _attempts(failures)}
        alias = next((f for f in failures[1:] if f.get('route') == 'media-alias'
                      and f.get('base_source') == first.get('base_source')), None)
        message = (tr(f"HTTP {code} renvoyé par {name}, pas par GameSourceHub ({first.get('where', '')[:80]}) : "
                   "le reverse proxy ne transmet pas /api/discovery/ à GameSourceHub.", f"HTTP {code} sent back by {name}, not by GameSourceHub ({first.get('where', '')[:80]}): the reverse proxy does not pass /api/discovery/ to GameSourceHub."))
        if alias and alias.get('answered_by') == 'gamesourcehub' and alias.get('failure_reason') == 'missing':
            message += (tr(' GameSourceHub répond bien, mais cette version ne sert pas encore Discovery sous '
                        '/api/media/discovery/ : le passer en 0.1.218, ou ajouter /api/discovery/ au routage du proxy.', ' GameSourceHub does answer, but this version does not serve Discovery under /api/media/discovery/ yet: move it to 0.1.218, or add /api/discovery/ to the proxy’s routing.'))
        elif alias and alias.get('answered_by') == 'proxy':
            message += tr(' /api/media/discovery/ est bloqué aussi : ajouter /api/discovery/ au routage vers GameSourceHub.', ' /api/media/discovery/ is blocked too: add /api/discovery/ to the routing towards GameSourceHub.')
        else:
            message += tr(' Ajouter /api/discovery/ au même routage que /api/media/.', ' Add /api/discovery/ to the same routing as /api/media/.')
    elif first.get('answered_by') == 'gamesourcehub' and first.get('failure_reason') == 'access':
        message = (tr('GameSourceHub demande une authentification pour Discovery : ajouter GSH_PUBLIC_DISCOVERY=1 '
                   '(lecture seule) côté serveur.', 'GameSourceHub asks for an authentication for Discovery: add GSH_PUBLIC_DISCOVERY=1 (read only) on the server side.'))
    elif first.get('failure_reason') == 'access':
        message = (tr(f"Accès Discovery refusé (HTTP {code}, {first.get('where', '')[:160]}) : GSH_PUBLIC_DISCOVERY=1 côté "
                   'GameSourceHub, ou authentification du reverse proxy à ouvrir pour /api/discovery/.', f"Discovery access refused (HTTP {code}, {first.get('where', '')[:160]}): GSH_PUBLIC_DISCOVERY=1 on the GameSourceHub side, or the reverse proxy’s authentication to open for /api/discovery/."))
    elif first.get('answered_by') == 'gamesourcehub' and first.get('failure_reason') == 'missing':
        message = (tr(f"GameSourceHub répond 404 sur {first.get('where', '')[:160]} : version sans Discovery ou préfixe "
                   "d'URL erroné (URL publique du service média / GSH_DISCOVERY_PUBLIC_URL).", f"GameSourceHub answers 404 on {first.get('where', '')[:160]}: version without Discovery or wrong URL prefix (public URL of the media service / GSH_DISCOVERY_PUBLIC_URL)."))
    elif first.get('failure_reason') == 'disabled':
        message = tr('Discovery désactivée côté GameSourceHub (index absent ou en construction) : générer les exports unified.', 'Discovery disabled on the GameSourceHub side (index missing or being built): generate the unified exports.')
    else:
        message = f"{first.get('error')} ({first.get('where', '')[:160]})"
    keep = {k: first.get(k) for k in ('failure_reason', 'http_status', 'answered_by', 'proxy_kind', 'base_source', 'route')}
    return {'ok': False, 'fallback': True, 'error': message, **keep, 'attempts': _attempts(failures)}


def _attempts(failures):
    return [{k: f.get(k) for k in ('base_source', 'route', 'http_status', 'answered_by', 'proxy_kind', 'failure_reason')}
            for f in failures[:8]]


def _explain_access(first, name):
    keep = {k: first.get(k) for k in ('failure_reason', 'http_status', 'answered_by', 'proxy_kind', 'base_source', 'route')}
    return {'ok': False, 'fallback': True, **keep,
            'error': (tr(f"Accès refusé par {name} (HTTP {first.get('http_status')}, {first.get('where', '')[:160]}), pas par "
                      'GameSourceHub : ouvrir /api/discovery/ en lecture sans authentification sur le proxy, comme '
                      '/api/media/ (GSH_PUBLIC_DISCOVERY=1 suffit côté GameSourceHub).', f"Access refused by {name} (HTTP {first.get('http_status')}, {first.get('where', '')[:160]}), not by GameSourceHub: open /api/discovery/ for reading without authentication on the proxy, like /api/media/ (GSH_PUBLIC_DISCOVERY=1 is enough on the GameSourceHub side)."))}


def _route_key(candidates, token_hash):
    return (tuple(root for _, root in candidates), token_hash)


@observed('discovery.route_probe')
def _select_route(candidates, headers, token_hash, *, refresh=False, patience=0):
    """Probe capabilities on each candidate root and form; remember the first that works."""
    key = _route_key(candidates, token_hash)
    with _ROUTE_LOCK:  # concurrent Store requests wait for one probe instead of starting their own
        now = time.monotonic()
        known = _ROUTES.get(key)
        if known and not refresh:
            return known[1:], None
        failures = []
        deadline = now + (patience or 11)  # the frontend RPC waits 15 s; nobody waits for a probe behind the page
        for source, root in candidates:
            for form, prefix in _FORMS:
                if time.monotonic() > deadline:
                    break
                url = root + prefix + 'capabilities'
                try:
                    doc, _ = _fetch_observed(url, headers=headers, timeout=max(.5, min(patience or 5, deadline - time.monotonic())), max_bytes=1024 * 1024)   # within the 11 s
                except Exception as exc:
                    info = _failure(exc, url, source, form)
                    failures.append(info)
                    # GameSourceHub itself refused, or the network failed: the alias on the
                    # same host cannot change the answer. Only a proxy answer is worth it.
                    if info['answered_by'] != 'proxy':
                        break
                    continue
                result = _normalize('capabilities', doc, root + '/')
                if result.get('ok'):
                    route = (root, prefix, source)
                    _ROUTES[key] = (time.monotonic(), *route)
                    _LAST_FAILURE.clear()
                    found = {**result, 'base_source': source, 'route': form, 'source': 'GameSourceHub Discovery'}
                    with _LOCK:  # callers waiting on this probe read it instead of fetching again
                        previous = _CACHE.get((url, token_hash))
                        if store_contract.invalidate_revision(_CACHE, root + prefix, token_hash, previous[1] if previous else None, found):
                            count('discovery.revision_invalidations')
                        _CACHE[(url, token_hash)] = (time.monotonic(), deepcopy(found))
                    return route, found
                failures.append({**result, 'answered_by': 'gamesourcehub', 'base_source': source, 'route': form,
                                 'where': _where(url), 'failure_reason': 'disabled'})
                break
        _ROUTES.pop(key, None)
        explained = _explain(failures)
        _LAST_FAILURE.clear(); _LAST_FAILURE.update({k: v for k, v in explained.items() if k != 'error'})
        return None, explained


def _known_route(candidates, token_hash):
    # Read without the probe's lock (one dict read): Home, games and metadata waited up to 16 s behind a probe for a
    # route already taken away, past the interface's 15 s.
    known = _ROUTES.get(_route_key(candidates, token_hash))
    return known[1:] if known else None


def restore_route(candidates, token_hash, route, capabilities):
    """The route and the capabilities of the last good answer (gsh_discovery_kept), until the service gives them again: a request made
    meanwhile goes where that answer came from, with the filters it knows. Never over a route already verified."""
    if not isinstance(route, (list, tuple)) or len(route) != 3 or route[1] not in {prefix for _, prefix in _FORMS} or (route[2], route[0]) not in candidates:
        return False
    key, root, prefix, source = _route_key(candidates, token_hash), *route
    with _LOCK:
        if key in _ROUTES:
            return False
        _ROUTES[key] = (time.monotonic(), root, prefix, source)
        _CACHE.setdefault((root + prefix + 'capabilities', token_hash), (time.monotonic() - _CACHE_TTL['capabilities'] - 1, deepcopy(capabilities)))
    return True


def discovery_route_status():
    """Diagnostic export: which root/form answered, or why none did (no URL, no token)."""
    live = [(source, form) for (_, _, form, source) in list(_ROUTES.values())]   # never behind a probe
    forms = {prefix: name for name, prefix in _FORMS}
    return {'routes': [{'base_source': s, 'route': forms.get(f, f)} for s, f in live[:4]],
            'last_failure': dict(_LAST_FAILURE)}


@operation
def query_discovery(app, kind='capabilities', options=None, *, patience=0):
    """``patience``: the seconds a request behind the page may take (gsh_discovery_kept); 0, the page waits for it."""
    kind = str(kind or '').lower()
    if kind not in _VALID_KINDS:
        return {'ok': False, 'fallback': True, 'error': tr('Demande refusée par le Catalogue', 'Request refused by the Catalog')}
    count('discovery.'+kind+'.calls')
    candidates = discovery_candidates(app)
    if not candidates:
        legacy = _root(discovery_url(app) or '')
        candidates = [('configured', legacy)] if legacy else []
    if not candidates:
        return {'ok': False, 'fallback': True, 'failure_reason': 'unconfigured', 'error': tr('Aucun catalogue en ligne n’est réglé', 'No online catalog is set up')}
    if kind in store_contract.KINDS and not store_contract.path(kind, options):
        return {'ok':False,'error':tr('Identifiant Store refusé', 'Store identifier refused')}
    params = _params(kind, options)
    if kind == 'metadata' and not params.get('ids'):
        return {'ok': False, 'fallback': True, 'error': tr('Aucun identifiant metadata valide', 'No valid metadata identifier')}
    token = os.environ.get('GAMEDECK_GSH_DISCOVERY_TOKEN', '').strip()
    token_hash = hashlib.sha256(token.encode('utf-8')).hexdigest()
    headers = {**GSH_CLIENT_HEADERS, 'Accept': 'application/json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    refresh_requested = bool(isinstance(options, dict) and options.get('refresh') is True and kind in ('home', 'capabilities'))
    backoff_key = (_route_key(candidates, token_hash), token_hash)
    now = time.monotonic()
    with _LOCK:
        if kind == 'capabilities' and not refresh_requested and now < _CAPABILITIES_RETRY_AFTER.get(backoff_key, 0):
            # Negative cache: do not re-probe every candidate each time the Store opens.
            explained = _CAPABILITIES_RETRY_AFTER.get(('explained',) + backoff_key)
            if isinstance(explained, dict) and explained:
                return {**deepcopy(explained), 'cached': True}
            return {'ok': False, 'fallback': True, 'failure_reason': 'missing', 'http_status': 404, 'cached': True,
                    'error': tr('Le catalogue en ligne ne répond pas à cette demande : ouvrir le catalogue local ou réessayer', 'The online catalog does not answer this request: open the local catalog or try again')}
        if kind == 'metadata' and now < _METADATA_RETRY_AFTER.get(backoff_key, 0):
            return {'ok': False, 'fallback': True, 'error': tr('Index de métadonnées indisponible (nouvel essai différé)', 'Metadata index unavailable (next try postponed)')}
    if kind == 'capabilities':
        route, outcome = _select_route(candidates, headers, token_hash, refresh=refresh_requested or bool(patience), patience=patience)
        if route is None:
            if outcome.get('failure_reason') == 'missing':
                # Only an absent route is remembered (45 s); access/timeouts are retried at once.
                with _LOCK:
                    _CAPABILITIES_RETRY_AFTER[backoff_key] = time.monotonic() + 45
                    _CAPABILITIES_RETRY_AFTER[('explained',) + backoff_key] = deepcopy(outcome)
            return outcome
        with _LOCK:
            _CAPABILITIES_RETRY_AFTER.pop(backoff_key, None)
        if outcome is not None:
            outcome['source'] = 'GameSourceHub Discovery'
            return outcome
        # Route already known: fall through to the cached/coalesced capabilities read.
    if kind != 'capabilities' or route is None:
        # The Store always asks capabilities first; before that, the first root's
        # canonical route is used as is (no extra probe for a single request).
        route = _known_route(candidates, token_hash) or (candidates[0][1], '/api/discovery/', candidates[0][0])
    root, prefix, source = route
    similar = _similar_seed(options) if kind == 'games' else ''
    if similar:
        path = 'games/' + quote(similar, safe='') + '/similar'
        query = {'limit': params.get('limit', MAX_ITEMS)}
    else:
        path, query = (store_contract.path(kind, options) if kind in store_contract.KINDS else kind), params
    with _LOCK:cap_record = _CACHE.get((root+prefix+'capabilities',token_hash))
    if kind!='capabilities' and cap_record and scope_supported(cap_record[1]):query={**query,'client_domain':'gamedeck'}
    url = root + prefix + path + ('?' + urlencode(query) if query else '')
    # Changing credentials must not reuse responses fetched under another token.
    # The secret itself is never placed in an URL, cache key or diagnostic string.
    cache_key = (url, token_hash)
    with _LOCK:
        record = _CACHE.get(cache_key)
        if record and not patience and now - record[0] < (20 if refresh_requested else _CACHE_TTL[kind]):
            _CACHE.move_to_end(cache_key)
            count('discovery.'+kind+'.cache_hit')
            return deepcopy(record[1])
        flight = _INFLIGHT.get(cache_key)
        leader = flight is None
        if leader:
            flight = {'event': threading.Event(), 'result': None}
            _INFLIGHT[cache_key] = flight

    if not leader:
        count('discovery.'+kind+'.coalesced')
        # Each caller has its own wait limit; a stalled server must not hold the
        # RPC worker pool indefinitely. No second identical request is launched.
        if flight['event'].wait(9):
            return deepcopy(flight['result'])
        if record and now - record[0] < 3600:
            return {**deepcopy(record[1]), 'offline': True}
        return {'ok': False, 'fallback': True, 'error': tr('Le catalogue en ligne répond trop lentement', 'The online catalog answers too slowly')}

    result = {'ok': False, 'fallback': True, 'error': tr('Le catalogue en ligne ne répond pas', 'The online catalog is not answering')}
    try:
        try:
            doc, _ = _fetch_observed(url, kind=kind, headers=headers, timeout=patience or (5 if kind == 'metadata' else 7), max_bytes=1024 * 1024)
        except Exception as exc:
            # GameSourceHub < 0.1.218 has no random order (HTTP 400): same page, recommended order.
            if kind == 'games' and query.get('sort') == 'random' and getattr(exc, 'code', 0) == 400:
                retry = {**query, 'sort': 'recommended'}; retry.pop('seed', None)
                doc, _ = _fetch_observed(root + prefix + path + '?' + urlencode(retry), kind=kind, headers=headers, timeout=7,
                                    max_bytes=1024 * 1024)
                params = {**params, 'random_unsupported': True}
            else:
                raise
        # Keep reverse-proxy mounts when normalizing relative /api/media links.
        result = _normalize(kind, doc, root + '/', params.get('offset', 0), params.get('limit', MAX_ITEMS),
                            params.get('kind', 'genre'), params.get('ids', ''))
        if query.get('client_domain')=='gamedeck' and not valid_pc_result(kind,result):
            result={'ok':False,'code':'execution_context_mismatch','refreshRequired':True,'error':tr('Contexte PC incohérent ; actualiser le catalogue.', 'Inconsistent PC context; refresh the Store.')}
        if similar and result.get('ok'):
            result['total'] = len(result.get('items') or []); result['has_more'] = False
        if params.get('random_unsupported') and result.get('ok'):
            result['random_unsupported'] = True
        if not result.get('ok'):
            result = {**result, 'fallback': result.get('code')!='execution_context_mismatch'}
            if kind == 'metadata':
                with _LOCK: _METADATA_RETRY_AFTER[backoff_key] = time.monotonic() + 60
        else:
            if kind == 'metadata':
                with _LOCK: _METADATA_RETRY_AFTER.pop(backoff_key, None)
            result['source'] = 'GameSourceHub Discovery'
            result['route'] = {'/api/discovery/': 'discovery', '/api/media/discovery/': 'media-alias'}.get(prefix, prefix)
            with _LOCK:
                if kind in {'revision','capabilities'} and store_contract.invalidate_revision(_CACHE, root + prefix, token_hash, record[1] if record else None, result):
                    count('discovery.revision_invalidations')
                _CACHE[cache_key] = (time.monotonic(), deepcopy(result))
                _CACHE.move_to_end(cache_key)
                while len(_CACHE) > _CACHE_LIMIT:
                    _CACHE.popitem(last=False)
    except Exception as exc:
        result = _failure(exc, url, source, {'/api/discovery/': 'discovery'}.get(prefix, 'media-alias'))
        if result.get('answered_by') in ('proxy', 'gamesourcehub') and result.get('route') == 'discovery':
            # Same explicit message as capabilities (who answered, what to fix).
            result['error'] = _explain([result])['error']
        else:
            result['error'] = f"{result['error']} ({result.get('where', '')[:160]})"
        code = getattr(exc, 'code', 0)
        if code in (404, 502, 503) or not code:
            # The answering root may have moved (proxy change, server restart): probe again next time.
            _ROUTES.pop(_route_key(candidates, token_hash), None)   # one dict operation: never behind a probe
        if kind == 'metadata':
            with _LOCK: _METADATA_RETRY_AFTER[backoff_key] = time.monotonic() + 60
        if record and now - record[0] < 3600:
            result = {**deepcopy(record[1]), 'offline': True}
    finally:
        with _LOCK:
            flight['result'] = deepcopy(result)
            flight['event'].set()
            _INFLIGHT.pop(cache_key, None)
    return result


def resolve_discovery_entry(app, game_id='', store_appid=0, expected_title=''):
    """Only return a verified existing local catalogue item; remote IDs aren't install IDs."""
    from .catalog_match import _title_compatible
    catalog = app.catalog
    expected_title = str(expected_title or '').strip()[:240]
    if not expected_title:
        return None  # an unverified identifier alone is never an installation identity
    def verified(row):
        return (isinstance(row, dict) and row.get('id') and
                _title_compatible(expected_title, str(row.get('title') or '')))
    raw = str(game_id or '').strip()[:180]
    if raw:
        hit = catalog.get(raw)
        if verified(hit) and hit.get('id') == raw:
            return catalog.reconcile(raw)
    try: appid = int(store_appid or 0)
    except (TypeError, ValueError, OverflowError): appid = 0
    if 0 < appid < 0x80000000:
        hit = catalog.by_store_appid(appid)
        if verified(hit):
            return catalog.reconcile(str(hit['id']))
    if not appid:
        from .discovery_catalog_binding import existing_discovery_entry, igdb_binding_matches
        hit = existing_discovery_entry(catalog, raw)
        if verified(hit):
            resolved = catalog.reconcile(str(hit['id']))
            return resolved if verified(resolved) and igdb_binding_matches(resolved, raw) else None
    return None
