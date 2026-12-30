from .update_origin import update_sources
from .catalog_common import _jcopy, release_matches_game
from .catalog_perf import defer_cyclic_gc
from .versioning import newest_source
from .catalog_sqlite import MISS
from .catalog_metadata_deferred import deferred_for, with_deferred
from .catalog_found import with_found
from .catalog_installs import with_library
from .catalog_sessions import with_sessions
from .catalog_steady import picked
from .runtime_metrics import observed


class CatalogReadBaseMixin:
    @staticmethod
    def _steam_cdn_art(app_id):
        """Deterministic official Steam artwork URLs; no Store API request required."""
        try: aid=int(app_id or 0)
        except (TypeError,ValueError): aid=0
        if aid<=0 or aid>=0x80000000:return {}
        base=f'https://steamcdn-a.akamaihd.net/steam/apps/{aid}'
        return {'cover':f'{base}/library_600x900_2x.jpg','hero':f'{base}/library_hero.jpg','logo':f'{base}/logo.png','header':f'{base}/header.jpg'}

    def _project_catalog_artwork(self, g):
        """Same read-only artwork projection for cached, indexed and reconciled rows.

        Missing/legacy artwork must never yield a different API shape depending on
        whether reconcile_all took its fast path or wrote changed installation state.
        """
        if not isinstance(g, dict):return g
        self._project_update_state(g)
        art=g.get('artwork');fallback=self._steam_cdn_art(g.get('store_appid'))
        if fallback or not isinstance(art,dict):g['artwork']={**fallback,**(art if isinstance(art,dict) else {})}
        return g

    @staticmethod
    def _project_update_state(g):
        for k in ('update_version','update_provider','update_source_id','update_title'):g.pop(k,None)
        g['update_available']=False;g['update_unknown_version']=False
        if not g.get('installed'):return None
        installed=str(g.get('installed_version') or '').strip(); sources=update_sources(g)
        if installed:
            up=newest_source(sources,installed);g['update_available']=bool(up)
        elif g.get('adopted_shortcut'):
            up=newest_source(sources,'');g['update_unknown_version']=bool(up)
        else:up=None
        if up:
            g['update_version']=up.get('version');g['update_provider']=up.get('provider');g['update_source_id']=up.get('id');g['update_title']=up.get('title')
        return up

    @observed('catalog.document_load', memory=True)
    def _doc(self):
        d=self.store.load()
        if not isinstance(d,dict):d={}
        d.setdefault('schema',self.SCHEMA);d.setdefault('source_model_revision',0);d.setdefault('synced_at',0);d.setdefault('games',[]);d.setdefault('providers',{})
        # One non-object row (hand edit, foreign tool) made every catalogue RPC fail.
        games=d.get('games');d['games']=[g for g in games if isinstance(g,dict)] if isinstance(games,list) else []
        if not isinstance(d.get('providers'),dict):d['providers']={}
        with_library(self,with_sessions(self,with_found(self,d['games'])))   # what sessions changed and sheets found and the file does not hold yet; what the library says is installed
        return d

    def _handed_over(self,doc):
        """A document its writer just saved, about to be served: what a session changed meanwhile is not in it."""
        with_library(self,with_sessions(self,with_found(self,doc.get('games') or [])));return doc

    def list(self,include_stale=True):
        c=self._read_cache();rows=c['rows'] if include_stale else c['live']
        with defer_cyclic_gc():return _jcopy(rows)  # No gen-2 pass over a 100k-game copy

    def picked(self,keep,include_stale=True):return picked(self,keep,include_stale)

    def snapshot(self,include_stale=True):
        return self.list(include_stale)

    @staticmethod
    def _ensure_id_index(c):
        idx=c.get('by_id')
        if idx is None:
            idx={}
            for x in c['rows']:
                k=x.get('id')
                if k is not None and k not in idx:idx[k]=x
            c['by_id']=idx
        return idx

    def get(self,catalog_id):
        # Metadata found for this game and not yet written is part of what is read — asked before the game is.
        waiting=deferred_for(self,catalog_id)
        hit=self.index_get(catalog_id)                     # SQLite index first
        if hit is not MISS:return with_deferred(self,self._project_catalog_artwork(hit),waiting)
        c=self._read_cache();idx=self._ensure_id_index(c);row=idx.get(catalog_id)
        return with_deferred(self,_jcopy(row),waiting) if row is not None else None

    def get_many(self,catalog_ids):
        ids=[];seen=set()
        for raw in catalog_ids or []:
            cid=str(raw or '')
            if not cid or cid in seen:continue
            seen.add(cid);ids.append(cid)
        if not ids:return {}
        waiting={cid:deferred_for(self,cid) for cid in ids}
        hit=self.index_get_many(ids)
        if hit is not MISS:return {cid:with_deferred(self,self._project_catalog_artwork(row),waiting[cid]) for cid,row in hit.items()}
        c=self._read_cache();idx=self._ensure_id_index(c)
        return {cid:with_deferred(self,_jcopy(idx[cid]),waiting[cid]) for cid in ids if cid in idx}
