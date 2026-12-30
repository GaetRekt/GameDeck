"""GameDeck catalog federation suggestions from a GameSourceHub catalogSet.

DeckyHub-inspired *discovery*, not an untrusted automatic registry installer.
Official index/full companions are handled by ManifestProvider; only explicitly
advertised additional game catalogues are offered for one-click review/import.
The user must confirm importing any extra HTTPS endpoints. No media is fetched here.
"""
from __future__ import annotations

import hashlib
import ipaddress
import re
import time
from .federation_preflight import validate_candidate
from urllib.parse import urljoin, urlsplit, urlunsplit
from ..core.i18n import tr

SCHEMA = 'gamesourcehub-catalog-set-v1'
MAX_LINKED = 10


def safe_catalog_url(base: str, value: object) -> str:
    """Strict uncredentialed HTTPS, no fragment/private literal host/URL control chars."""
    if not isinstance(value, str) or not value or len(value) > 2048:
        return ''
    if any(c.isspace() or ord(c) < 32 for c in value):
        return ''
    try:
        url = urljoin(base, value.strip())
        p = urlsplit(url)
        if p.scheme != 'https' or not p.hostname or p.username or p.password or p.fragment:
            return ''
        host = p.hostname.lower()
        if host in {'localhost', 'localhost.localdomain'} or host.endswith('.localhost'):
            return ''
        try:
            ip = ipaddress.ip_address(host)
            if not ip.is_global:
                return ''
        except ValueError:
            pass
        return urlunsplit(p)
    except (ValueError, UnicodeError):
        return ''


def discover_federated_catalogs(document: object, document_url: str) -> list[dict]:
    if not isinstance(document, dict):
        return []
    cs = document.get('catalogSet')
    if not isinstance(cs, dict) or cs.get('schema') != SCHEMA:
        return []
    rows = []
    for field in ('additionalCatalogs', 'secondaryCatalogs', 'sources'):
        group = cs.get(field)
        if isinstance(group, list):
            rows.extend(group[:MAX_LINKED*2])
    # Explicitly named extra index documents; do not import catalog+index+hydra
    # companions which would duplicate *all* releases in one already-loaded feed.
    resources = cs.get('resources')
    if isinstance(resources, dict):
        for role, spec in list(resources.items())[:48]:
            if re.fullmatch(r'(?:secondary|alternative|external)[-_][A-Za-z0-9_.-]{1,55}', str(role), re.I):
                rows.append({**spec, 'name': spec.get('name') or role} if isinstance(spec, dict) else {'href': spec, 'name': role})
    found = []
    seen = set()
    own = safe_catalog_url(document_url, document_url)
    for row in rows:
        if len(found) >= MAX_LINKED:
            break
        if not isinstance(row, dict):
            continue
        kind = str(row.get('type') or 'manifest').casefold()
        if kind not in ('manifest', 'hydra'):
            continue
        raw = row.get('url') or row.get('href') or row.get('path')
        href = safe_catalog_url(document_url, raw)
        if not href or href == own or href in seen:
            continue
        seen.add(href)
        name = str(row.get('name') or row.get('title') or row.get('id') or 'Catalogue secondaire').strip()[:80]
        name = re.sub(r'[\x00-\x1f]', '', name) or 'Catalogue secondaire'
        token = hashlib.sha256(href.encode('utf-8')).hexdigest()[:12]
        found.append({'id': f'fed-{token}', 'name': name, 'type': kind, 'url': href, 'role': 'secondary'})
    return found


def federation_preview(manager, provider_id: str) -> dict:
    owner = (getattr(manager, 'providers', None) or {}).get(str(provider_id or ''))
    # Links are read from the last document loaded since GameDeck started; before
    # the first synchronisation the list is unknown, not empty.
    if not owner or not hasattr(owner, '_federation_links') or not getattr(owner, '_fetched', 1):
        return {'ok': False, 'error': tr('Synchroniser cette source pour voir ses catalogues liés', 'Sync this source to see its linked catalogs'), 'items': []}
    links = [dict(x) for x in (getattr(owner, '_federation_links', None) or [])]
    configured = {str(x.get('url') or '') for x in manager._rows() if isinstance(x, dict)}
    for item in links:
        item['configured'] = item['url'] in configured
    return {'ok': True, 'items': links, 'count': len(links), 'pending': sum(not x['configured'] for x in links)}


def import_federated_catalogs(manager, provider_id: str) -> dict:
    """Import in ONE save; an invalid link cannot partially mutate providers.json."""
    result = federation_preview(manager, provider_id)
    if not result['ok']:
        return result
    existing = manager._rows()
    seen_urls = {str(x.get('url') or '') for x in existing}
    seen_ids = {str(x.get('id') or '') for x in existing}
    new = []
    deadline = time.monotonic() + 20
    for candidate in result['items']:
        if candidate['url'] in seen_urls:
            continue
        if candidate['id'] in seen_ids:
            return {'ok': False, 'error': tr('Collision de clé de catalogue : aucune modification', 'Catalogue key collision: nothing changed')}
        check = getattr(manager, '_validate_common', None)
        if callable(check) and check(candidate):
            return {'ok': False, 'error': tr('Catalogue lié non valide : aucune modification', 'Linked catalogue not valid: nothing changed')}
        try:
            row = manager._row_from_config(candidate, enabled=True)
            built = manager._build(row)
        except (ValueError, TypeError, KeyError, OSError):
            return {'ok': False, 'error': tr('Catalogue lié non compatible : aucune modification', 'Linked catalogue not compatible: nothing changed')}
        if not built:
            return {'ok': False, 'error': tr('Catalogue lié non compatible : aucune modification', 'Linked catalogue not compatible: nothing changed')}
        remaining = deadline - time.monotonic()
        if remaining <= 0:return {'ok': False, 'error': tr('Vérification des catalogues expirée : aucune modification', 'Catalogue check expired: nothing changed')}
        probe = getattr(manager, '_probe_federated_catalog', validate_candidate)
        probe_result = probe(row, timeout=min(8, remaining))
        if time.monotonic() > deadline:return {'ok': False, 'error': tr('Vérification des catalogues expirée : aucune modification', 'Catalogue check expired: nothing changed')}
        if not isinstance(probe_result, dict) or probe_result.get('ok') is not True:
            return {'ok': False, 'error': (probe_result.get('error') if isinstance(probe_result, dict) else '') or tr('Catalogue secondaire invalide : aucune modification', 'Invalid secondary catalogue: nothing changed')}
        new.append(row)
        seen_urls.add(row['url']); seen_ids.add(row['id'])
    if new and not _commit_import(manager, existing, new):
        return {'ok':False,'error':tr('Les sources ont changé pendant la vérification ; réessayer. Aucune importation effectuée.', 'The sources changed during the check; try again. Nothing was imported.')}
    return {'ok': True, 'added': len(new), 'skipped': len(result['items'])-len(new), 'count': len(result['items']),
            'note': tr('Lancer une synchronisation du catalogue pour charger les nouvelles sources', 'Start a catalogue sync to load the new sources')}


def _commit_import(manager, existing, new):
    """No network under the store lock; do not overwrite concurrent source edits."""
    store = getattr(manager, 'store', None)
    if store is None:  # In-memory provider adapters.
        if manager._rows() != existing:return False
        manager._save(existing + new);return True
    class Changed(RuntimeError):pass
    def update(rows):
        if [r for r in rows if isinstance(r,dict)] != existing:raise Changed()
        rows.extend(new)
    try:store.mutate(update)
    except Changed:return False
    # load() takes _load_lock before store.lock. Never reverse that order by
    # calling it inside the persistence transaction.
    manager.load()
    return True
