"""GameSourceHub 0.1.176 media-service contract.

The catalogue only advertises the service. Game media are resolved lazily by canonical
identity so a 10k+ library never turns into 10k HTTP requests at sync time.
"""
from __future__ import annotations

import re
import urllib.parse

from ..core.secure_fetch import fetch_json
from .manager_shared import GSH_CLIENT_HEADERS

MEDIA_SCHEMA = 'gamesourcehub-media-service-v1'
_ASSET_PATH = re.compile(r'(?:^|/)api/media/assets/[0-9a-fA-F]{64}$')



def _safe_base(value):
    raw=str(value or '').strip().rstrip('/')
    try:p=urllib.parse.urlsplit(raw)
    except ValueError:return ''
    if p.scheme.casefold()!='https' or not p.hostname or p.username is not None or p.password is not None:return ''
    return urllib.parse.urlunsplit((p.scheme,p.netloc,p.path.rstrip('/'),'',''))


def discovery_service_meta(doc, document_url=''):
    """Optional v0.1.199 public Discovery service advertisement.

    Resolve only absolute HTTPS endpoints; never follow a relative community-feed
    reference to a different server while discovering remote catalogue features.
    """
    if not isinstance(doc, dict): return {}
    catalog_set = doc.get('catalogSet') if isinstance(doc.get('catalogSet'), dict) else {}
    # GameSourceHub (0.1.208+) publishes it under catalogSet.gameDeck.storefront;
    # only catalogSet.storefront was read, so its GSH_DISCOVERY_PUBLIC_URL was never used.
    game_deck = catalog_set.get('gameDeck') if isinstance(catalog_set.get('gameDeck'), dict) else {}
    # Prefer the modern GameDeck announcement when both locations exist. Older
    # exports may contain an empty legacy storefront alongside the valid nested one.
    # Fall back to legacy for older GameSourceHub exports.
    modern = game_deck.get('storefront')
    legacy = catalog_set.get('storefront')
    storefront = modern if isinstance(modern, dict) and modern else (legacy if isinstance(legacy, dict) else {})
    raw = doc.get('discoveryService') or catalog_set.get('discoveryService') or catalog_set.get('discovery') or storefront
    if not isinstance(raw, dict): return {}
    url = _safe_base(raw.get('baseUrl') or raw.get('base_url') or raw.get('publicUrl') or
                     raw.get('public_url') or raw.get('url') or raw.get('href'))
    if not url:
        # v206 advertises metadataUrl via catalogSet.storefront; derive only
        # the exact /api/discovery/ prefix, never a made-up third-party origin.
        endpoint = _safe_base(storefront.get('metadataUrl') or storefront.get('metadata_url'))
        if endpoint and endpoint.endswith('/api/discovery/metadata'):
            url = endpoint[:-len('/metadata')]
    if not url: return {}
    advertised = _safe_base(storefront.get('metadataUrl') or storefront.get('metadata_url'))
    # Only trust the metadata URL when it is on the advertised Discovery origin.
    # An export/third-party catalogue must not redirect GameDeck's token to
    # an arbitrary server, even if it published a plausible metadataUrl.
    metadata_url = ''
    if advertised:
        parsed = urllib.parse.urlsplit(advertised)
        discovery = urllib.parse.urlsplit(url)
        base_path = discovery.path.rstrip('/')
        # GameSourceHub's baseUrl is its root: metadataUrl = root + /api/discovery/metadata.
        if (parsed.netloc == discovery.netloc and parsed.path.rstrip('/') in
                {base_path + '/metadata', base_path + '/api/discovery/metadata'}):
            metadata_url = advertised
    try: batch_max = min(100, max(1, int(storefront.get('metadataBatchMax') or 100)))
    except (TypeError, ValueError, OverflowError): batch_max = 100
    return {'discovery_service': {'base_url': url, 'metadata_url': metadata_url,
                                  'metadata_batch_max': batch_max}}

def media_service_meta(doc, document_url=''):
    discovered = discovery_service_meta(doc, document_url)
    raw=doc.get('mediaService') if isinstance(doc,dict) else None
    if not isinstance(raw,dict) or str(raw.get('schema') or '')!=MEDIA_SCHEMA:return discovered
    base=_safe_base(raw.get('baseUrl') or raw.get('base_url'))
    if not base:return discovered
    try:version=int(raw.get('contractVersion') or raw.get('contract_version') or 1)
    except (TypeError,ValueError):return discovered
    if version!=1:return discovered
    return {**discovered, 'media_service':{'schema':MEDIA_SCHEMA,'contract_version':1,'base_url':base}}


def _asset_url(base, value):
    if isinstance(value,dict):
        value=value.get('url') or value.get('href') or value.get('path') or value.get('assetUrl') or value.get('asset_url')
    if not isinstance(value,str) or not value.strip():return ''
    try:
        absolute=urllib.parse.urljoin(base+'/',value.strip())
        src=urllib.parse.urlsplit(base);dst=urllib.parse.urlsplit(absolute)
    except ValueError:return ''
    if dst.scheme.casefold()!='https' or not dst.hostname or dst.username is not None or dst.password is not None:return ''
    if (src.hostname or '').casefold()!=(dst.hostname or '').casefold() or src.port!=dst.port:return ''
    if not _ASSET_PATH.search(dst.path or ''):return ''
    return urllib.parse.urlunsplit((dst.scheme,dst.netloc,dst.path,dst.query,''))


def extract_media_artwork(doc, base):
    from ..core.artwork_roles import project_artwork
    return project_artwork(doc, lambda value: _asset_url(base, value))


def fetch_media_artwork(service, canonical_game_id):
    base=_safe_base((service or {}).get('base_url') or (service or {}).get('baseUrl'))
    gid=str(canonical_game_id or '').strip()
    if not base or not gid:return {}
    endpoint=base+'/api/media/games/'+urllib.parse.quote(gid,safe='')
    doc,_=fetch_json(endpoint,headers={**GSH_CLIENT_HEADERS,'Accept':'application/json'},timeout=10,max_bytes=2*1024*1024)
    return extract_media_artwork(doc,base)
