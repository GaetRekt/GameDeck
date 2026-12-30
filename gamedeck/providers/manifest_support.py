"""Support methods of :class:`ManifestProvider` kept out of the facade module.

* the compact-index probe accepts the same ceiling as the full manifest — a 450 MiB
  GameSourceHub catalogue publishes an index larger than the former 128 MiB probe cap,
  which silently fell back to the full manifest and then hit the 256 MiB limit;
* refreshes are conditional (ETag / Last-Modified): an unchanged catalogue costs one
  304 answer instead of a full transfer and re-normalisation.  Validators are committed
  only once the rows parsed from that answer are published.
"""
from .gamesourcehub_index import NOT_MODIFIED
from .catalog_federation import discover_federated_catalogs
from .manager_shared import INDEX_PROBE_TIMEOUT
from .manifest_runtime import ManifestRuntimeMixin


class ManifestSupportMixin(ManifestRuntimeMixin):
    _LEGACY_DEFAULTS = (('version', ''), ('artwork', {}), ('description', ''), ('runner', 'native'), ('steam_appid', None),
                        ('achievements', []), ('genres', []), ('developers', []), ('publishers', []), ('umu_gameid', None), ('store', None))

    @classmethod
    def _legacy_search_row(cls, pid, x):
        return {'provider': pid, 'id': x['id'], 'title': x['title'],
                **{k: x[k] if k in x else (d.copy() if isinstance(d, (dict, list)) else d) for k, d in cls._LEGACY_DEFAULTS}}

    def _validators_for(self, url):
        loaded = bool(self._items or self._normalized_rows) and getattr(self, '_effective_manifest_url', '') == url
        return (getattr(self, '_validators', None) or {}).get(url) if loaded else None

    def _fetched_document(self, url, doc, meta):
        if doc is None and (meta or {}).get('not_modified'):
            return NOT_MODIFIED
        self.__dict__.setdefault('_pending_validators', {})[url] = {
            k: str(meta.get(k) or '') for k in ('etag', 'last_modified') if (meta or {}).get(k)}
        return doc

    def _fetch_index_url(self, url, progress=None):
        from .gamesourcehub_index_rows import fetch_index   # The releases of a compact index become rows as they are read
        return fetch_index(self, url, progress, INDEX_PROBE_TIMEOUT)

    def _commit_validators(self):
        pending = self.__dict__.setdefault('_pending_validators', {})
        url = getattr(self, '_effective_manifest_url', '')
        current = pending.pop(url, None)
        self._validators = {url: current} if current else {}
        self._last_refresh_not_modified = False
        pending.clear()

    def _gsh_prepare_full_items(self, items, meta, progress=None):
        items[:] = [x for x in items if isinstance(x, dict) and x.get('title')]
        return self._gsh_normalize_items(items, meta, progress, consume=True)


__all__ = ['ManifestSupportMixin']
