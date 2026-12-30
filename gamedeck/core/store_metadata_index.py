"""Steam AppID index facade: state/cache, fetch and exact matching."""
import time
from .gil_friendly import cooperative_json_loads
from .atomic_io import atomic_read_text
from .release_metadata import match_title_variant, normalize_match_name
from .store_metadata_index_state import StoreAppIndexStateMixin
from .title_scripts import foreign_key
from .store_metadata_index_fetch import StoreAppIndexFetchMixin
from .redaction import redact_text
from .i18n import tr


class StoreAppIndexMixin(StoreAppIndexFetchMixin, StoreAppIndexStateMixin):
    def warm_app_index(self,force=False,cancel_event=None):
        """Best-effort exact Steam-name index used before public Store search.

        Valve marks the legacy complete public app list as deprecated. GameDeck uses
        it only as a best-effort exact-name seed. Permanent endpoint failures use a
        long backoff; transient network failures retry sooner and never occur per game.
        """
        with self._app_index_lock:
            if not force and self._app_index is not None:
                source=str(self._app_index_info.get('source') or '')
                if source not in {'stale-cache','catalog-known'} or self._recent_app_list_failure():return dict(self._app_index_info)
            if not force and self._app_index is None and self._app_index_info.get('source')!='none' and not self._app_index_info.get('available'):
                # A fresh Steam-client seed must still be built even when a previous
                # public app-list request is under backoff.  This is exactly the case
                # where the local seed is most useful: it lets the scan keep matching
                # native-library titles without performing any network request.
                if self._recent_app_list_failure() and not self._runtime_app_rows:return dict(self._app_index_info)
                self._app_index_info={'available':False,'source':'none','apps':0,'keys':0,'error':''}
            path=self._app_list_path();cached=None;fresh=False
            try:
                if path.is_file():
                    cached=cooperative_json_loads(atomic_read_text(path,encoding='utf-8',max_bytes=self.APP_LIST_MAX_BYTES+16*1024*1024))  # ~200k apps
                    fresh=(time.time()-float(cached.get('fetched_at') or 0))<self.APP_LIST_TTL
            except Exception as ex:
                self.logs.add('warning',f'Steam app-list cache: {ex}');cached=None
            doc=cached if fresh else None;source='cache' if fresh else 'none';fetch_error=''
            recent_failure=None if (doc is not None or force) else self._recent_app_list_failure()
            if doc is None and recent_failure is not None:
                fetch_error=tr(f"Liste publique Steam temporairement ignorée ({recent_failure['kind']}, nouvel essai dans ~{max(1,recent_failure['remaining']//60)} min)", f"Public Steam list skipped for now ({recent_failure['kind']}, next try in ~{max(1,recent_failure['remaining']//60)} min)")
                if cached and self._app_rows(cached):doc=cached;source='stale-cache'
                else:source='unavailable'
            if doc is None and source!='unavailable':
                try:
                    remote=self._download_app_list()
                    rows=self._app_rows(remote)
                    if rows:
                        doc={'fetched_at':int(time.time()),'apps':[{'appid':int(x.get('appid') or 0),'name':str(x.get('name') or '')} for x in rows if isinstance(x,dict) and x.get('appid') and x.get('name')]}
                        if cancel_event is not None and cancel_event.is_set():
                            return {'available':False,'source':'cancelled','apps':0,'keys':0,'error':tr('Annulé', 'Cancelled')}
                        try:self._atomic_json(path,doc)
                        except Exception as ex:self.logs.add('warning',f'Steam app-list save: {ex}')
                        source='network'
                except Exception as ex:
                    if cancel_event is not None and cancel_event.is_set():
                        return {'available':False,'source':'cancelled','apps':0,'keys':0,'error':tr('Annulé', 'Cancelled')}
                    fetch_error=redact_text(ex);self._remember_app_list_failure(ex)
                    # A stale official cache is better than hammering storesearch for
                    # thousands of exact titles; it is used only for exact name hits.
                    if cached and self._app_rows(cached):doc=cached;source='stale-cache'
            rows=self._app_rows(doc or {})
            if (not rows and source=='network') or (not rows and source=='none' and not fetch_error):
                fetch_error=fetch_error or tr('Liste publique Steam: réponse vide', 'Public Steam list: empty answer')
                if cancel_event is not None and cancel_event.is_set():
                    return {'available':False,'source':'cancelled','apps':0,'keys':0,'error':tr('Annulé', 'Cancelled')}
                self._remember_app_list_failure(RuntimeError('réponse vide'),'permanent',self.APP_LIST_PERMANENT_RETRY_AFTER)
            runtime=list(self._runtime_app_rows or [])
            known=self._known_catalog_rows();combined=list(rows)+runtime+known
            if not combined:
                self._app_index=None
                self._app_index_info={'available':False,'source':source if source!='none' else 'unavailable','apps':0,'keys':0,'error':fetch_error or tr('Liste publique Steam indisponible', 'Public Steam list unavailable')}
                return dict(self._app_index_info)
            self._app_index=self._build_app_index(combined)
            if cancel_event is not None and cancel_event.is_set():
                return {'available':False,'source':'cancelled','apps':0,'keys':0,'error':tr('Annulé', 'Cancelled')}
            if rows and source in {'network','cache'}:self._clear_app_list_failure()
            if rows:effective_source=source
            elif runtime and known:effective_source='steam-client+catalog-known'
            elif runtime:effective_source='steam-client'
            else:effective_source='catalog-known'
            self._app_index_info={'available':True,'source':effective_source,'apps':self._app_index['apps'],'keys':len(self._app_index['exact']),'error':fetch_error}
            return dict(self._app_index_info)

    def local_exact(self,entry):
        """Return one unambiguous exact AppID candidate without Store requests."""
        if self._app_index is None:self.warm_app_index()
        idx=self._app_index
        if not idx:return None
        targets=self._queries(entry);found={}
        # Exact normalized names have priority. Edition-stripped variants are a
        # second pass and are accepted only when they still resolve to one AppID.
        for bucket_name,values in (('exact',targets),('variant',[match_title_variant(x) for x in targets])):
            bucket=idx[bucket_name]
            for target in values:
                key=normalize_match_name(target);key=foreign_key(target,key) or key
                rows=bucket.get(key) or []
                if len(rows)!=1:continue
                aid,name=rows[0];score=self._score(target,name)
                prev=found.get(aid)
                if not prev or score>prev['score']:
                    found[aid]={'app_id':aid,'name':name,'score':score,'query':target,'tiny_image':'','local_index':True}
            if found:
                ranked=sorted(found.values(),key=lambda x:x['score'],reverse=True)
                if len(ranked)==1 or ranked[0]['score']>=ranked[1]['score']+.05:
                    return ranked[0]
        return None
