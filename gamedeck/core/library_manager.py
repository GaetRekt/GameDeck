import time
from .store import JsonStore
from .versioning import version_key
from .catalog_sqlite import MISS
from .library_query_cache import LibraryPages
from .runtime_metrics import observed


class LibraryManager:
    SORTS = {'title','installed_at','updated_at','last_played','provider','size','version'}

    def __init__(self, path, catalog, library):
        self.store = JsonStore(path, {})
        self.catalog = catalog
        self.library = library
        self._pages = LibraryPages()

    def _prefs(self):
        d = self.store.load()
        return d if isinstance(d, dict) else {}

    def set_pref(self, catalog_id, patch):
        allowed = {'favorite','hidden','category','notes'}
        patch = {k:v for k,v in dict(patch or {}).items() if k in allowed}
        def mut(data):
            row = dict(data.get(catalog_id) or {})
            if 'favorite' in patch: row['favorite'] = bool(patch['favorite'])
            if 'hidden' in patch: row['hidden'] = bool(patch['hidden'])
            if 'category' in patch: row['category'] = str(patch['category'] or '')[:80]
            if 'notes' in patch: row['notes'] = str(patch['notes'] or '')[:500]
            row['updated_at'] = int(time.time())
            data[catalog_id] = row
        self.store.mutate(mut)
        return {'ok': True, 'prefs': self._prefs().get(catalog_id, {})}


    @observed('library.legacy_snapshot')
    def _query_snapshot(self):
        """Return catalogue rows with live install state without rewriting catalog.json.

        The advanced library is queried on every debounced search/page turn. Calling
        reconcile_all() there reparsed and potentially rewrote a 100+ MiB catalogue for
        a read-only UI action. CatalogService already maintains an identity-keyed read
        cache, so reuse it and project the current library state onto shallow copies.
        Test doubles and older CatalogService implementations keep the historical fallback.
        """
        if hasattr(self.library, 'list'):
            lib_rows = list(self.library.list())
            libs = {x.get('id'): x for x in lib_rows}
            if all(hasattr(self.catalog, name) for name in ('_read_cache', '_library_lookup', '_apply_installed')):
                cached = self.catalog._read_cache()
                base = list((cached or {}).get('rows') or [])
                find = self.catalog._library_lookup(lib_rows)
                entries = []
                for e0 in base:
                    e = dict(e0)
                    self.catalog._apply_installed(e, find(e.get('id'), e.get('sources') or []))
                    entries.append(e)
                return entries, libs.get
            if hasattr(self.catalog, 'reconcile_all'):
                return self.catalog.reconcile_all(), libs.get
        # Minimal catalog/library doubles used by unit tests and compatibility tooling.
        entries = [self.catalog.reconcile(e0.get('id')) or e0 for e0 in self.catalog.list(True)]
        return entries, self.library.get

    @observed('library.query')
    def query(self, query='', filters=None, sort='title', descending=False, limit=500, offset=0, with_total=False):
        filters = dict(filters or {})
        prefs = self._prefs()
        q = str(query or '').strip().casefold()
        normalized_sort = sort if sort in self.SORTS else 'title'
        indexed = self._pages.query(self, q, filters, normalized_sort, descending,
                                    max(1,min(2000,_as_int(limit,500))), max(0,_as_int(offset,0)), with_total, prefs)
        if indexed is not MISS:
            return indexed
        rows = []
        entries, lib_get = self._query_snapshot()
        known_ids = {str(e.get('id') or '') for e in entries}
        categories = sorted({
            str(pref.get('category') or '').strip()
            for cid, pref in prefs.items()
            if str(cid) in known_ids and isinstance(pref, dict) and str(pref.get('category') or '').strip()
        }, key=str.casefold)
        for e in entries:
            pref = dict(prefs.get(e.get('id')) or {})
            if q and q not in str(e.get('title') or '').casefold():
                continue
            if filters.get('installed') is True and not e.get('installed'): continue
            if filters.get('installed') is False and e.get('installed'): continue
            if filters.get('updates') and not e.get('update_available'): continue
            if filters.get('favorite') and not pref.get('favorite'): continue
            if filters.get('hidden') is True and not pref.get('hidden'): continue
            if filters.get('hidden') is False and pref.get('hidden'): continue
            if not filters.get('include_hidden') and pref.get('hidden'): continue
            category=str(filters.get('category') or '').strip().casefold()
            if category and str(pref.get('category') or '').casefold()!=category: continue
            provider = str(filters.get('provider') or '')
            if provider and not any(str(s.get('provider') or '') == provider for s in (e.get('sources') or [])): continue
            runner = str(filters.get('runner') or '')
            game = lib_get(e.get('installed_game_id')) if e.get('installed_game_id') else None
            if runner and str((game or {}).get('runner') or '') != runner: continue
            size = 0
            try: size = int((game or {}).get('installed_size') or (game or {}).get('size') or 0)
            except Exception: size = 0
            row = {**e, 'prefs': pref, 'runner': (game or {}).get('runner'), 'install_dir': (game or {}).get('install_dir'), 'library_size': size,
                   'favorite': bool(pref.get('favorite')), 'hidden': bool(pref.get('hidden')), 'category': pref.get('category') or ''}
            rows.append(row)
        sort = sort if sort in self.SORTS else 'title'
        def key(x):
            if sort == 'title':
                from .library_query_projection import title_key
                return title_key(x.get('title'))
            if sort == 'provider': return str(((x.get('sources') or [{}])[0]).get('provider') or '')
            if sort == 'size': return int(x.get('library_size') or 0)
            if sort == 'version': return version_key(x.get('installed_version')) or ()
            if sort == 'last_played': return int(x.get('last_played') or 0)
            if sort == 'installed_at': return int(x.get('installed_at') or 0)
            return int(x.get('updated_at') or x.get('synced_at') or 0)
        rows.sort(key=key, reverse=bool(descending))
        if sort == 'version':
            # Keep entries without a numeric version at the end in both directions.
            rows.sort(key=lambda x: version_key(x.get('installed_version')) is None)
        from .library_query_projection import order_rank
        rows.sort(key=order_rank)   # Installed first, parasite titles last, in both directions
        cap=max(1,min(2000,_as_int(limit,500)))
        start=max(0,_as_int(offset,0))
        page=rows[start:start+cap]
        if with_total:
            return {'ok':True,'items':page,'total':len(rows),'offset':start,'limit':cap,'categories':categories}
        return page


def _as_int(value, default):
    """Normalize untrusted RPC paging values without leaking ValueError/OverflowError."""
    try:
        return int(value) if value not in (None, '') else default
    except (TypeError, ValueError, OverflowError):
        return default
