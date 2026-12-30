"""Small additive provider service contracts persisted with catalogue health."""
import hashlib

def provider_catalog_meta(provider, previous=None):
    """Small additive service contracts kept once in provider health, not per release."""
    try:desc=provider.describe() if provider is not None else {}
    except Exception:desc={}
    media=desc.get('media_service') if isinstance(desc,dict) else None
    if not isinstance(media,dict) and isinstance(previous,dict):media=previous.get('media_service')
    out = {'media_service':dict(media)} if isinstance(media,dict) and media.get('schema')=='gamesourcehub-media-service-v1' and media.get('base_url') else {}
    # Discovery cannot infer its server from a forge raw URL after cold load.
    # Persist only small announcements, bound to this exact configured source URL.
    desc = desc if isinstance(desc, dict) else {}
    url = str(desc.get('url') or '')
    key = hashlib.sha256(url.encode()).hexdigest()
    schema = desc.get('manifest_schema')
    if schema in {'gamesourcehub-index-v1', 'gamesourcehub-manifest-v1'} and url:
        snapshot = {'source_sha256': key, 'manifest_schema': schema}
        for name in ('discovery_service', 'media_service'):
            service = desc.get(name)
            base = service.get('base_url') if isinstance(service, dict) else None
            if isinstance(base, str) and 0 < len(base) <= 2048:
                snapshot[name] = {'base_url': base}
        if any(name in snapshot for name in ('discovery_service', 'media_service')):
            out['discovery_snapshot'] = snapshot
    elif schema is None and url:
        # An unrefreshed provider may preserve an already source-bound snapshot.
        # Never stamp legacy, unbound media metadata with a newly trusted URL.
        saved = previous.get('discovery_snapshot') if isinstance(previous, dict) else None
        if isinstance(saved, dict) and saved.get('source_sha256') == key:
            out['discovery_snapshot'] = dict(saved)
    return out
