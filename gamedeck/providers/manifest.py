import asyncio; from ..core.i18n import tr
import threading
import time
from .base import Provider
from ..core.transport_uri import canonicalize_remote_item
from .gamesourcehub import (GameSourceHubMixin, GSH_SCHEMA, GSH_METHOD_MARKER, _split_gsh_method_id,
                            _multipart_http_parts, _text)
from .gamesourcehub_index import GameSourceHubIndexMixin, GSH_INDEX_SCHEMA, NOT_MODIFIED, FullManifestWarming, is_index_doc
from .gamesourcehub_resolver import GameSourceHubResolverMixin, manifest_resolver_meta
from .gamesourcehub_media import media_service_meta
from ..core.secure_fetch import fetch_json_large
from .manager_shared import REMOTE_CATALOG_MAX_BYTES, REMOTE_CATALOG_TIMEOUT, SOURCE_HTTP_HEADERS
from .manifest_support import ManifestSupportMixin, discover_federated_catalogs
from .manifest_refresh import ensure_refresh_for_search, refresh_for_search, release_document, prepare_variants, resting, named
from ..core.json_stream import StreamedDocument
from .gamesourcehub_downloads import unit_variants, unit_resolve, invalidate_unit
class ManifestProvider(ManifestSupportMixin, GameSourceHubIndexMixin, GameSourceHubMixin, GameSourceHubResolverMixin, Provider):
    """Reader for both GameDeck schema=1 and GameSourceHub manifest-v1.
    The legacy GameDeck manifest contract is kept untouched. GameSourceHub rows are
    normalized into the same safe provider/search/resolve contract used by Hydra,
    while retaining the structured metadata that Hydra JSON cannot carry.
    """
    def __init__(self, config):
        self.id = config['id']
        self.name = config.get('name', self.id)
        self.url = config['url']; self.resolver_url = str(config.get('resolver_url') or '')
        self.enabled = config.get('enabled', True)
        self._items = []
        self._fetched = 0
        self._schema = None
        self._meta = {}
        self._row_cache = None
        self._normalized_rows = None
        self._row_cache_lock = threading.RLock()
        self._search_refresh_task = None  # shared across timed-out interactive searches
        self._last_refresh_not_modified = False
        self._gsh_index_init();self._federation_links = []
    def describe(self):
        out = {'id': self.id, 'name': self.name, 'enabled': self.enabled, 'url': self.url, 'type': 'manifest'}
        if self._schema is not None:
            out['manifest_schema'] = self._schema
        for key in ('generated_at', 'manifest_source', 'manifest_source_name', 'manifest_stats', 'manifest_mode', 'identity_binding', 'download_contract_version', 'media_service', 'discovery_service'):
            if self._meta.get(key) not in (None, '', {}):
                out[key] = self._meta[key]
        return out
    async def refresh(self, progress=None):
        if not self.url.startswith('https://'):
            raise ValueError('Manifest URL must use HTTPS')
        doc = await asyncio.to_thread(self._gsh_fetch_preferred, progress)
        if doc is NOT_MODIFIED:
            # Explicit unchanged marker lets per-source sync skip grouping/merge.
            self._mark_refresh_unchanged();return
        if not isinstance(doc, dict):
            raise ValueError('Unsupported manifest root')
        # Freshly streamed documents are exclusively ours: consume them while building rows.
        owned = isinstance(doc, StreamedDocument)
        if doc.get('schema') == 'romdeck-source-v1':
            raise ValueError('ROMDeck catalogue cannot be loaded by GameDeck')
        name = self.name
        if doc.get('schema') == 1 and isinstance(doc.get('games'), list):
            schema = 1
            items = [x for x in doc.get('games', []) if isinstance(x, dict) and x.get('id') and x.get('title')]
            meta = {}
        elif doc.get('schema') == GSH_SCHEMA and isinstance(doc.get('items'), list):
            schema = GSH_SCHEMA
            items = doc.pop('items') if owned else list(doc.get('items'))
            meta = {'generated_at': doc.get('generatedAt') or '', 'manifest_source': doc.get('source') or '',
                    'manifest_source_name': doc.get('sourceName') or '', 'manifest_stats': dict(doc.get('stats') or {}) if isinstance(doc.get('stats'), dict) else {}}
            if name == self.id:name = _text(doc.get('sourceName') or ('GameSourceHub' if not doc.get('source') else f"GameSourceHub · {doc.get('source')}"), 128) or name
        elif is_index_doc(doc):
            schema = GSH_INDEX_SCHEMA;items=[]
            normalized,meta = await asyncio.to_thread(self._gsh_index_prepare, doc, progress, owned)
            if name == self.id:name='GameSourceHub'
        else:
            raise ValueError('Unsupported manifest schema')
        document_url=getattr(self,'_effective_manifest_url','') or self.url;meta['manifest_document_url']=document_url;meta.update(manifest_resolver_meta(doc,document_url));meta.update(media_service_meta(doc,document_url))
        normalized = locals().get('normalized')
        if schema == GSH_SCHEMA:
            # CPU-heavy release parsing stays off Decky's asyncio thread. Keep only
            # normalized rows afterwards so a 100+ MiB feed is not retained twice.
            normalized = await asyncio.to_thread(self._gsh_prepare_full_items, items, meta, progress)
            items = []
        # Publish one coherent snapshot. A concurrent search must see either the old
        # feed+metadata or the new feed+metadata, never a half-refreshed combination.
        with self._row_cache_lock:
            stale = [(self._items, self._normalized_rows, self._row_cache)]
            self._schema = schema
            self._items = items
            self._normalized_rows = normalized
            self._meta = meta;self._federation_links = discover_federated_catalogs(doc, document_url)
            self.name = name
            self._row_cache = None
            self._fetched = time.time();self._search_refresh_diagnostic = {'ok':True,'at':int(self._fetched)}
            self._commit_validators()
        # The previous feed and the parsed document are freed off the event loop,
        # in slices (a 100k-row list dropped here froze Decky for its whole deallocation).
        doc_box = [doc] if owned else []
        doc = items = normalized = None
        await release_document(doc_box, stale)
    def _fetch_url(self, url, progress=None, timeout=None, element_hook=None):
        # disk-spooled, stream-parsed; conditional when rows from this URL are loaded.
        doc, meta = fetch_json_large(url, headers=SOURCE_HTTP_HEADERS, timeout=timeout or REMOTE_CATALOG_TIMEOUT, max_bytes=REMOTE_CATALOG_MAX_BYTES,
                                     progress=progress, validators=self._validators_for(url), element_hook=element_hook)
        return self._fetched_document(url, doc, meta)
    def _fetch_url_streaming(self, url, element_hook, validators=None):
        return fetch_json_large(url, headers=SOURCE_HTTP_HEADERS, timeout=REMOTE_CATALOG_TIMEOUT, max_bytes=REMOTE_CATALOG_MAX_BYTES,
                                element_hook=element_hook, validators=validators)
    def _fetch(self, progress=None):return self._fetch_url(self.url,progress)
    def _stale(self):
        return (self._schema is None and not self._items and not self._normalized_rows) or time.time() - self._fetched > 600
    async def search(self, q, progress=None):
        if self._stale():
            try:
                if self._items or self._normalized_rows: resting(self) or ensure_refresh_for_search(self,progress)
                else: await refresh_for_search(self,progress)
            except Exception:
                if self._schema is None and not self._items and not self._normalized_rows:raise RuntimeError((getattr(self,'_search_refresh_diagnostic',{}) or {}).get('message') or tr('Chargement de la source impossible.', 'The source could not be loaded.')) from None
        needle = str(q or '').casefold().strip()
        if self._schema in {GSH_SCHEMA,GSH_INDEX_SCHEMA}:
            if progress:
                try: progress({'phase':'projecting','items_done':len(self._normalized_rows or []),'items_total':len(self._normalized_rows or [])})
                except Exception: pass
            return await asyncio.to_thread(self._gsh_search, needle)
        out = []
        for x in self._items:
            if needle in str(x.get('title', '')).casefold():
                out.append(self._legacy_search_row(self.id, x))
        return out
    def invalidate_variant_cache(self,gid):
        """Drop only install-method caches for ``gid``; next explicit retry revalidates full GSH data."""
        if invalidate_unit(self) or self._schema != GSH_INDEX_SCHEMA:return
        base_id,_=_split_gsh_method_id(gid)
        stale=None
        lock=getattr(self,'_index_full_lock',None)
        if lock is None:return
        with lock:
            self._index_full_cache.pop(base_id,None)
            stale=self._index_full_snapshot
            self._index_full_snapshot=None
        if stale:
            try:stale[1].close()
            except Exception:pass
    async def variants(self, gid, source_hint=None, nonblocking=False):
        unit = await unit_variants(self, gid, source_hint)
        if unit is not None:return unit
        hint=source_hint if isinstance(source_hint,dict) else {}
        if str(hint.get('manifest_schema') or '')==GSH_SCHEMA and str(hint.get('provider') or '')==self.id and str(hint.get('id') or '')==str(gid):return self._gsh_method_variants(hint)
        if not await prepare_variants(self):return []
        if self._schema==GSH_INDEX_SCHEMA:
            if nonblocking and not self.gsh_index_lookup_ready(gid,hint):raise FullManifestWarming(self.gsh_warm_full_snapshot())  # Dialog polls
            row=await asyncio.to_thread(self._gsh_index_full_row,gid,hint);return self._gsh_method_variants(row) if row else []
        if self._schema != GSH_SCHEMA:return await super().variants(gid)
        return await asyncio.to_thread(self._gsh_variants_for_id, gid)
    async def resolve(self, gid, source_hint=None):
        handled, unit = await unit_resolve(self, gid, source_hint)
        if handled:return unit
        if not self._items and not self._normalized_rows:
            await named(self, self.refresh())
        if self._schema == GSH_SCHEMA:return await asyncio.to_thread(self._gsh_resolve_for_id, gid)
        if self._schema == GSH_INDEX_SCHEMA:
            row=await asyncio.to_thread(self._gsh_index_full_row,gid)
            if not row:return None
            _,method=_split_gsh_method_id(gid);methods=self._gsh_method_variants(row)
            return next((x for x in methods if str(x.get('variant_id') or '')==method),None) if method else (methods[0] if methods else None)
        x = next((x for x in self._items if x.get('id') == gid), None)
        if not x:
            return None
        allowed = {'id', 'title', 'kind', 'url', 'uri', 'transport', 'filename', 'runner', 'executable', 'checksum', 'artwork', 'installer', 'install', 'description', 'version', 'steam_appid', 'achievements', 'genres', 'developers', 'publishers', 'umu_gameid', 'store'}
        out = {k: v for k, v in x.items() if k in allowed}
        out['provider'] = self.id
        # The URI decides the lane: declared torrent + game.zip remains direct HTTP.
        out = canonicalize_remote_item(out)
        # A remote feed describes *downloadable* games only. canonicalize_remote_item
        # sets kind to http/torrent/metadata from the URI; anything else (e.g. a feed
        # declaring kind=local with an arbitrary `executable` path) has no download
        # transport and must never stage a Steam shortcut to a feed-chosen local file
        # Local games come only from the configured local-folder provider.
        if out.get('kind') not in {'http', 'torrent', 'metadata'}:
            return None
        return out
