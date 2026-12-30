"""Retire an owned rich snapshot without changing active readers or Steam deltas."""
from .catalog_runtime_delta import remember_light_snapshot
from .runtime_metrics import count


def retire_for_metadata_write(catalog):
    # Caller owns store.lock. Cold readers wait for the transaction; existing
    # readers keep their immutable snapshot until they finish using it.
    from .catalog_index_wait import retire_pending
    retire_pending(catalog)
    cache = getattr(catalog, '_rc', None)
    if cache is None:
        return
    remember_light_snapshot(catalog, cache)
    count('catalog.metadata_retired_rows', len(cache.get('rows') or []))
    cache = None  # no local reference retained while our owner's tree is released
    catalog.drop_read_cache()
