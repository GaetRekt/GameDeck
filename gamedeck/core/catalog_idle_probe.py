"""Read-only cache lifetime facts; never load, trim or serialize the rich snapshot."""
import time

def cache_lifetime(owner):
    cache=getattr(owner,'_rc',None)
    cache=cache if isinstance(cache,dict) else {}
    try:used=float(getattr(owner,'_rc_used_at',0) or 0)
    except (TypeError,ValueError):used=0
    key=cache.get('key');index_key='-'.join(str(x) for x in key) if isinstance(key,(tuple,list)) else ''
    waiter=getattr(owner,'_index_waiter',None);done=getattr(waiter,'done',None)
    return {'rich_rows':len(cache.get('rows') or []),
            'seconds_since_rich_read':round(max(0,time.monotonic()-used),3) if used>0 else None,
            'snapshot_index_match':bool(index_key and index_key==getattr(owner,'_idx_key',None)),
            'index_borrower_pending':bool(done is not None and not done.is_set())}


OWN = frozenset(('catalog_snapshot_retire', 'catalog_runtime_cache', 'catalog_perf'))


def count_full_read(owner, frames):
    """One more complete reading of the catalogue, under what asked for it: the first name behind the cache itself."""
    if not hasattr(owner, '__dict__'):return
    reads = owner.__dict__.setdefault('_full_reads', {})
    reason = next((name for name in frames if name.split('.')[0] not in OWN), 'other')
    if reason in reads or len(reads) < 24:reads[reason] = reads.get(reason, 0) + 1
