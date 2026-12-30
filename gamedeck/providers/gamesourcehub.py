"""GameSourceHub row cache and install-method projection.
Public method variants include the historical ``direct-multipart`` contract.
"""
import contextlib
import hashlib
import time
import urllib.parse
from .gamesourcehub_row import build_gsh_row
from .gsh_installer_hints import with_method_hints
from .gamesourcehub_compact import row_value
from ..core.catalog_perf import catalog_worker_guard
from .gamesourcehub_resolver import order_methods, resolver_method_variants, requires_runtime_resolution, with_runtime_multipart
from .gamesourcehub_transport import (
    GSH_SCHEMA, GSH_METHOD_MARKER, _text, _safe_list, _installable,
    _direct_filename, _multipart_http_parts, _primary_uri, _kind_transport,
    _host_service, _method_hosts, _split_gsh_method_id, structured_method_variants,
)
class GameSourceHubMixin:
    def _gsh_shadow(self, meta):  # what `build_gsh_row` needs of this provider for one normalisation run
        shadow=object.__new__(self.__class__);shadow.id=self.id;shadow.url=self.url;shadow._gsh_source_identity_contract=getattr(self,'_gsh_source_identity_contract',None);shadow._gsh_verified_service_origin=getattr(self,'_gsh_verified_service_origin','');shadow._meta=meta;shadow._rich_memo={}
        return shadow

    def _gsh_normalize_items(self, items, meta, progress=None, compact_index=None, consume=False):
        """Normalize a GameSourceHub snapshot in a worker thread (``consume`` drops
        each raw item once normalised; cyclic GC deferred like other catalogue builds)."""
        shadow=self._gsh_shadow(meta)
        out=[];total=len(items)
        with catalog_worker_guard():
            for index in range(total):
                item=items[index]
                if consume:items[index]=None
                out.append(build_gsh_row(shadow,item,index,compact_index))
                if not (index&63):time.sleep(0)
                if progress and (index==0 or (index+1)==total or not ((index+1)&255)):
                    try:progress({'phase':'normalizing','items_done':index+1,'items_total':total})
                    except Exception:pass
        return out

    def _gsh_id(self, item, index, primary=''):
        ids = [str(x).strip() for x in _safe_list(item.get('uri_ids')) if str(x).strip()]
        source = _text(item.get('source') or self._meta.get('manifest_source') or 'gamesourcehub', 96)
        release_id = str(item.get('release_id') or '').strip()
        if release_id: token = release_id
        elif ids: token = ids[0]
        else:
            token = hashlib.sha1(f"{source}|{item.get('title')}|{primary}|{index}".encode('utf-8', 'ignore')).hexdigest()[:16]
        safe_source = ''.join(ch if ch.isalnum() or ch in '._-' else '-' for ch in source)[:48] or 'source'
        return f'gsh-{safe_source}-{token[:48]}'

    def _gsh_row(self, item, index):
        return build_gsh_row(self, item, index)

    def _gsh_rows(self):
        normalized = getattr(self, '_normalized_rows', None)
        if normalized is not None:
            self._rows_used_at = time.time()      # Rows nobody uses are given back (manifest_rows_release)
            return normalized
        key = (id(self._items), self._fetched, len(self._items))
        with getattr(self, '_row_cache_lock', None) or contextlib.nullcontext():
            if self._row_cache and self._row_cache[0] == key:
                return self._row_cache[1]
            rows = [self._gsh_row(x, i) for i, x in enumerate(self._items)]
            self._row_cache = (key, rows)
            return rows

    @staticmethod
    def _gsh_base(row):
        return {k: row_value(row, k) for k in (
            'provider', 'id', 'title', 'identity_title', 'release_title', 'search_titles', 'version',
            'description', 'artwork', 'artwork_meta', 'installer_hints', 'genres', 'developers', 'publishers', 'steam_appid', 'runner', 'size_bytes', 'size_text',
            'upload_date', 'filename_hint', 'tags', 'manifest_schema', 'origin_source', 'page_url',
            'content_kind', 'multiplayer', 'coop', 'release_store', 'emulator', 'languages', 'language_count', 'multi_language', 'catalog_language_count', 'language_evidence', 'bonus_evidence', 'version_display', 'date_evidence',
            'has_dlc', 'all_dlcs', 'dlc_count', 'dlcs', 'has_bonus', 'bonus_count', 'bonuses', 'release_group',
            'execution_context', 'play_via', 'platforms', 'payload_platforms', 'release_date', 'published_at', 'updated_at', 'source_added_at',
            'scraped_at', 'capability', 'uri_ids', 'hydra_date', 'hydra_date_kind', 'download_uris', 'hydra43_uri_groups', 'hydra43_group_count', 'hydra43_complete_method_count',
            'source_extra', 'seeders', 'canonical_game_id', 'canonical_title', 'release_id', 'catalog_identity',
            'identity_match_method', 'identity_confidence', 'identity_binding_version', 'identity_ambiguous', 'source_id', 'source_identity',
            'index_compact', 'canonical_latest_version', 'canonical_versions', 'canonical_release_count', 'content_role',
            'base_game_identity', 'mod_identity', 'auxiliary_identity', 'composite_components', 'identity_class', 'identity_class_reason', 'includes_base_game', 'requires_base_game', 'online_fix_available', 'online_play', 'client_observations', 'size_meaning', 'size_full_bytes', 'release_variant', 'hypervisor_bypass', 'hypervisor_required', 'hypervisor_provider', 'hypervisor_cpu_support', 'hypervisor_guide_url', 'hypervisor_requires_virtualization', 'hypervisor_requires_reboot', 'hypervisor_requires_test_signing', 'launch_requirements', 'download_contract_version', 'download_readiness', 'download_summary', 'download_package_contract', 'download_options_summary', 'runtime_resolver_type', 'runtime_resolver_endpoint', 'runtime_resolver_id', 'runtime_resolver_status', 'runtime_resolver_reason'
        )}

    def _gsh_method_variants(self, row):
        """Alternative install-time transports; retain release IDs and grouped volumes."""
        if row.get('gsh_selection_blocked'):return []
        uris = [x for x in (row.get('download_uris') or []) if _installable(x)]
        base_id = str(row.get('id') or '')
        base = self._gsh_base(row)
        resolvers, out = with_runtime_multipart(base,row,resolver_method_variants(base,row)), []  # Resolvers last, volumes grouped
        structured=structured_method_variants(base,row,base_id)
        if structured or row.get('download_package_contract')=='gamesourcehub-download-options-v1':return with_method_hints(row,order_methods(structured,resolvers))
        if not uris:return with_method_hints(row,resolvers)

        torrents = [x for x in uris if str(x.get('url') or '').lower().startswith('magnet:')
                    or str(x.get('url') or '').lower().split('?', 1)[0].endswith('.torrent')]
        if torrents:
            uri = _primary_uri(torrents)
            kind, transport = _kind_transport(uri)
            item = dict(base)
            item.update({
                'id': f'{base_id}{GSH_METHOD_MARKER}torrent', 'base_id': base_id,
                'variant_id': 'torrent', 'method_label': 'Torrent · qBittorrent',
                'method_uri_count': len(torrents), 'method_file_count': 1,
                'kind': kind, 'transport': transport, 'uri': uri,
                'download_uris': torrents, 'method_hosts': _method_hosts(torrents),
            })
            out.append(item)

        directs = [x for x in uris if str(x.get('url') or '').lower().startswith('https://')
                   and not str(x.get('url') or '').lower().split('?', 1)[0].endswith('.torrent') and not requires_runtime_resolution(x,row.get('download_contract_version'))]
        if directs:
            parts = _multipart_http_parts(directs)
            if parts:
                item = dict(base)
                item.update({
                    'id': f'{base_id}{GSH_METHOD_MARKER}direct-multipart', 'base_id': base_id,
                    'variant_id': 'direct-multipart',
                    'method_label': 'Direct · ' + (' + '.join(_method_hosts([{'url':u} for part in parts for u in [part.get('url'), *(part.get('mirrors') or [])] if u])) or 'HTTP') + ' · multipart',
                    'method_uri_count': sum(1 + len(x.get('mirrors') or []) for x in parts),
                    'method_file_count': len(parts), 'kind': 'http', 'transport': 'http-multipart',
                    'parts': parts, 'url': parts[0]['url'], 'filename': _text(parts[0]['filename'], 255),
                    'download_uris': [{'url':u,'kind':'direct','host':_host_service(u)} for part in parts for u in [part.get('url'), *(part.get('mirrors') or [])] if u],
                    'method_hosts': _method_hosts([{'url':u} for part in parts for u in [part.get('url'), *(part.get('mirrors') or [])] if u]),
                    'executable': False,
                })
                out.append(item)
            else:
                # Independent direct files/mirrors stay distinct choices.  We cannot
                # safely assume two arbitrary URLs are mirrors of the same payload.
                for index, selected in enumerate(directs):
                    url = str(selected.get('url') or '')
                    filename = _text(_direct_filename(selected), 255)
                    token = hashlib.sha1(url.encode('utf-8', 'ignore')).hexdigest()[:10]
                    host = _text(selected.get('host') or urllib.parse.urlsplit(url).hostname or '', 128)
                    service = _host_service(host or url) or 'HTTP'
                    detail = _text(selected.get('label') or '', 128)
                    method_label = f'Direct · {service}' + (f' · {detail}' if detail and detail.casefold() not in {service.casefold(), filename.casefold()} else '')
                    item = dict(base)
                    item.update({
                        'id': f'{base_id}{GSH_METHOD_MARKER}direct-{token}', 'base_id': base_id,
                        'variant_id': f'direct-{token}', 'method_label': method_label,
                        'method_uri_count': 1, 'method_file_count': 1,
                        'kind': 'http', 'transport': 'http', 'url': url, 'filename': filename,
                        'download_uris': [selected], 'method_hosts': [service],
                        'executable': False,
                    })
                    for key in ('checksum', 'download_readiness'):
                        if selected.get(key): item[key] = _text(selected.get(key), 160)
                    out.append(item)
        return with_method_hints(row,order_methods(out, resolvers))

    def _gsh_search(self, needle):
        rows = self._gsh_rows()
        out = []
        needle = str(needle or '').casefold().strip()
        with catalog_worker_guard():  # 100k+ row copies must not trigger GC passes
            for row in rows:
                if needle:
                    hay = ' '.join([str(row.get('title') or ''), str(row.get('release_title') or ''), str(row.get('origin_source') or ''), *[str(x) for x in row.get('search_titles') or []]]).casefold()
                    if needle not in hay:continue
                out.append(dict(row))
        return out

    def _gsh_find_row(self, base_id):
        return next((r for r in self._gsh_rows() if r.get('id') == base_id), None)

    def _gsh_variants_for_id(self, gid):
        base_id, _ = _split_gsh_method_id(gid)
        row = self._gsh_find_row(base_id)
        return self._gsh_method_variants(row) if row else []

    def _gsh_resolve_for_id(self, gid):
        base_id, method = _split_gsh_method_id(gid)
        row = self._gsh_find_row(base_id)
        if not row:
            return None
        methods = self._gsh_method_variants(row)
        if method:
            return next((x for x in methods if str(x.get('variant_id') or '') == method), None)
        return methods[0] if methods else None

