"""Steam-facing catalogue projections kept out of the hot cache facade."""
from __future__ import annotations

from .catalog_common import _jcopy
from .catalog_perf import defer_cyclic_gc
from .catalog_sqlite import MISS


def population_ids(owner, limit=200000):
    """Return only ordered IDs eligible for durable Steam population."""
    # Every field read here is in the compact rows. The whole catalogue was parsed for this list each time
    # a population started (2.7 s and 700 MB).
    out=[];limit=max(1,int(limit or 200000))
    # A catalogue with no file of its own (a double) has only its parsed rows.
    for g in (owner._light_cached() if getattr(owner,'store',None) is not None else owner._read_cache()['rows']):
        if ((not g.get('stale') or g.get('installed') or g.get('adopted_shortcut'))
            and (not g.get('identity_unreliable') or g.get('installed') or g.get('adopted_shortcut'))
            and not g.get('steam_native_link') and g.get('id')):
            out.append(str(g.get('id')))
            if len(out)>=limit:break
    return out


def _projected(owner, g):
    return _jcopy({**{k:g[k] for k in owner.STEAM_KEYS if g.get(k) is not None},
                   'sources':[{'provider':x.get('provider'),'id':x.get('id'),'version':x.get('version')} for x in (g.get('sources') or []) if x.get('provider') or x.get('id')],
                   'source_count':len(g.get('sources') or [])})


def projection(owner, catalog_ids=None):
    """Compact Steam rows; indexed O(batch) lookup for population leases."""
    requested=[str(x) for x in (catalog_ids or []) if x]
    if requested:
        indexed=owner.index_get_many(requested)
        if indexed is not MISS:
            rows=[indexed[cid] for cid in requested if cid in indexed]
            owner.release_idle_cache()
        else:
            c=owner._read_cache();by_id=c.get('by_id')
            if by_id is None:
                by_id={str(g.get('id') or ''):g for g in c['rows'] if g.get('id')};c['by_id']=by_id
            rows=[by_id[cid] for cid in requested if cid in by_id]
    else:
        whole=getattr(owner,'picked',None)
        if callable(whole):return whole(lambda g:_projected(owner,g))
        rows=owner._read_cache()['rows']
    with defer_cyclic_gc():return [_projected(owner,g) for g in rows]
