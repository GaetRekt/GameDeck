from .runtime_metrics import observed
import os
import time
from .catalog_common import _jcopy
from .catalog_perf import defer_cyclic_gc
from .catalog_sqlite import MISS, CatalogSqliteIndexMixin, file_key
from .catalog_runtime_delta import light_delta, version_for_key; from .catalog_light_pages import light_page as _light_page
from .catalog_snapshot_retire import current_snapshot, refuse_while_stopping, retire_for_parse
from .catalog_runtime_media import media_services_for_entry as _media_services_for_entry
from .catalog_runtime_steam import population_ids as _steam_population_ids, projection as _steam_projection; from .title_year import as_known, other_game
class CatalogRuntimeCacheMixin(CatalogSqliteIndexMixin):
    LIGHT_KEYS=('id','title','steam_appid','store_appid','installed','installed_game_id','installed_version','installed_source','installed_source_id','installed_origin_source','installed_source_identity','steam_native_link',
                'update_available','update_unknown_version','update_version','update_provider','update_source_id','stale','adopted_shortcut','adopted_external',
                'adopted_version_method','installation_state','install_present','missing_since','source_missing','title_origin','playtime_seconds','last_played','launch_failures','identity_unreliable','update_declined')
    LIGHT_SOURCE_KEYS=('provider','id','version','size_bytes','kind','transport','seeders','release_date','published_at','upload_date')
    STEAM_KEYS=LIGHT_KEYS+('artwork','retired_steam_appids');light_page=_light_page   # The compact catalogue, page by page

    def _read_cache(self):
        """Parsed catalog + indexes, keyed on the file's identity (inode, mtime_ns, size):
        Steam-UI bridges query it several times per second, saves are atomic renames.
        Returned objects are shared: callers must treat them as read-only."""
        key=self._file_identity()
        self._rc_used_at=time.monotonic()
        c=current_snapshot(self,key)
        if c:return c
        # single-flight cold parse (4 concurrent cold readers parsed it 4 times). Take the lock load() takes anyway, re-check.
        refuse_while_stopping(self)
        lock=getattr(getattr(self,'store',None),'lock',None)
        if lock is None:return self._build_read_cache(key)
        with lock:
            key=self._file_identity();c=current_snapshot(self,key)
            if c:return c
            return self._build_read_cache(key)

    def _file_identity(self):
        try:st=os.stat(self.store.path);return (st.st_ino,st.st_mtime_ns,st.st_size)
        except (OSError,AttributeError,TypeError):return None

    def _build_read_cache(self,key,doc=None):
        # GC deferred (and the parse frozen) — building a 100k-game cache used to
        # trigger 100-500 ms gen-2 passes that froze Decky; ``doc`` seeds it after a merge.
        with defer_cyclic_gc():return self._build_read_cache_now(key,doc)

    @observed('catalog.parse', memory=True)
    def _build_read_cache_now(self,key,doc=None):
        retire_for_parse(self, doc is not None)
        doc=self._doc() if doc is None else self._handed_over(doc);rows=doc.get('games',[])
        # Project legacy artwork without requiring a destructive resync.
        for x in rows:self._project_catalog_artwork(x)
        live=[x for x in rows if not x.get('stale')]
        by_store={}
        def store_rank(x):
            return (1 if x.get('installed') else 0, 0 if x.get('stale') else 1, len(x.get('sources') or []))
        for x in rows:
            try:n=int(x.get('store_appid') or 0)
            except Exception:n=0
            # A vanished, uninstalled provider row must not keep advertising a
            # 'Télécharger avec GameDeck' offer on the Steam Store. An already
            # installed row wins over an uninstalled duplicate even when its provider
            # disappeared: opening the existing local install is safer than reinstalling.
            if not n or (x.get('stale') and not x.get('installed')):continue
            prev=by_store.get(n)
            if prev is None or store_rank(x)>store_rank(prev):by_store[n]=x
        c={'key':key,'rows':rows,'live':live,'by_store':by_store,'index':None,'providers':None,
           'synced_at':doc.get('synced_at',0),'provider_health':doc.get('providers',{}),'schema':doc.get('schema',self.SCHEMA),'source_model_revision':int(doc.get('source_model_revision') or 0)}
        self._rc=c
        if key is not None:self._schedule_index_build(c)   # SQLite index for hot reads
        return c

    @observed('catalog.light_projection')
    def _light_snapshot(self):
        with self.store.lock:return self._light_snapshot_locked()

    def _light_snapshot_locked(self):
        """Build the compact Steam/UI projection once per catalog.json version.

        The returned list is internal/read-only. Public helpers below always return a
        deep copy so frontend/RPC callers can never mutate the parsed-catalogue cache.
        """
        from .catalog_index_projection import indexed_light
        indexed=indexed_light(self)
        if indexed is not MISS:return indexed
        c=self._read_cache()
        if c.get('light') is None:
            with defer_cyclic_gc():c['light']=[self._light_row(g) for g in c['rows']]
        return c.get('key'),c['light']

    def _light_cached(self):return self._light_snapshot()[1]

    def _light_row(self,g):
        g=as_known(g);row={k:g[k] for k in self.LIGHT_KEYS if g.get(k) is not None}
        srcs=g.get('sources') or []
        row['sources']=[{k:x[k] for k in self.LIGHT_SOURCE_KEYS if x.get(k) is not None} for x in srcs]
        row['source_count']=len(srcs)
        row['light']=True
        return row

    def light(self):
        """Compact independent rows for Steam-side caches and collections."""
        rows=self._light_cached()
        with defer_cyclic_gc():return _jcopy(rows)

    def light_since(self,known=''):
        """Return compact rows only when catalog.json changed since ``known``."""
        # « unchanged » is answered from the file identity, without parsing.
        try:
            if known and str(known)==file_key(self.store.path):return {'ok':True,'version':str(known),'unchanged':True}
        except (OSError,AttributeError,TypeError):
            pass
        key,current=self._light_snapshot()
        version=version_for_key(key)
        if known and str(known)==version and key is not None:
            return {'ok':True,'version':version,'unchanged':True}
        delta=light_delta(self,known,current)
        if delta is not None:return {'ok':True,'version':version,'delta':delta,'total':len(current)}
        with defer_cyclic_gc():return {'ok':True,'version':version,'rows':_jcopy(current)}

    def steam_population_ids(self,limit=200000):return _steam_population_ids(self,limit)
    def steam_projection(self,catalog_ids=None):return _steam_projection(self,catalog_ids)

    def media_services_for_entry(self,entry):return _media_services_for_entry(self,entry)
    @observed('catalog.overview')
    def overview(self,limit=20):
        """Bounded preview survives idle release; never retain the rich catalogue."""
        from .catalog_overview import overview
        return overview(self, limit)

    def live_rows_and_index(self):
        from .steam_native import build_match_index
        c=self._read_cache()
        if c['index'] is None:c['index']=build_match_index(c['live'])
        return c['live'],c['index']

    def by_store_appid(self,app_id):
        try:n=int(app_id)
        except Exception:return None
        hit=self.index_by_store(n)
        row=self._read_cache()['by_store'].get(n) if hit is MISS else hit
        if row is None or other_game(row):return None   # its releases are another game's, of the same title: nothing has this number
        return _jcopy(row) if hit is MISS else self._project_catalog_artwork(row)
