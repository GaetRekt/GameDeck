"""Bind unit-download reads to the configured source's verified service announcement."""
import hashlib
import urllib.parse
from .gamesourcehub_download_http import origin, release_endpoint


def _service_root(value):
    if not isinstance(value, str) or not origin(value) or any(ord(c) <= 32 or ord(c) == 127 for c in value):return ''
    p = urllib.parse.urlsplit(value)
    path = p.path.rstrip('/')
    for suffix in ('/api/download-resolver/resolve', '/api/download-resolver/capabilities',
                   '/api/discovery/bootstrap', '/api/discovery/capabilities', '/api/discovery', '/api/media'):
        if path.endswith(suffix):path = path[:-len(suffix)];break
    return urllib.parse.urlunsplit(('https', p.netloc, path, '', ''))


def download_endpoint(provider, release_id):
    """Never read an endpoint from an individual release or a frontend request."""
    meta = getattr(provider, '_meta', {}) or {}
    candidates = [getattr(provider, 'resolver_url', ''), meta.get('runtime_resolver_url')]
    announcements = [meta]
    saved_info = getattr(provider, '_gsh_catalog_info', None)
    if callable(saved_info):
        try:
            saved = saved_info().get('providers', {}).get(provider.id, {}).get('discovery_snapshot', {})
            key = hashlib.sha256(provider.url.encode()).hexdigest()
            if saved.get('source_sha256') == key and saved.get('manifest_schema') in {'gamesourcehub-index-v1', 'gamesourcehub-manifest-v1'}:
                announcements.append(saved)
        except Exception:pass
    for announcement in announcements:
        for key in ('discovery_service', 'media_service'):
            service = announcement.get(key)
            if isinstance(service, dict):candidates.append(service.get('base_url'))
    root = next((root for root in map(_service_root, candidates) if root), '')
    if root:
        return root + '/api/store-downloads/releases/' + urllib.parse.quote(release_id, safe='')
    return release_endpoint(provider.url, release_id)
