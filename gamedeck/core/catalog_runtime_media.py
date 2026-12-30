"""Lazy GameSourceHub media-service lookup from provider-level catalogue metadata."""

def media_services_for_entry(owner,entry):
    from .catalog_index_projection import index_metadata
    from .catalog_sqlite import MISS
    meta=index_metadata(owner)
    providers=(owner._read_cache().get('provider_health') if meta is MISS else meta.get('providers')) or {}
    out=[];seen=set()
    for src in (entry or {}).get('sources') or []:
        pid=str(src.get('provider') or '');gid=str(src.get('canonical_game_id') or '').strip()
        meta=providers.get(pid) if isinstance(providers,dict) else None;service=meta.get('media_service') if isinstance(meta,dict) else None
        if not gid or not isinstance(service,dict):continue
        base=str(service.get('base_url') or '');key=(base,gid)
        if not base or key in seen:continue
        seen.add(key);out.append({'provider':pid,'canonical_game_id':gid,'service':dict(service)})
    return out
