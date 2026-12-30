from .discovery_install_commit import retain_store_selection
from .source_identity import apply_installed_identity
"""Catalogue merge transaction.
Historical reconciliation lives in ``catalog_merge_state``; this facade retains
the public API while keeping the persistence transaction small.
"""
import time
from .catalog_common import _jcopy, sort_key, stable_catalog_id
from .catalog_identity import select_fresh_title
from .release_metadata import clean_canonical_title
from .catalog_merge_state import CatalogMergeStateMixin
from .gil_friendly import release_owned
from .version_override import effective_game_version
class CatalogMergeMixin(CatalogMergeStateMixin):
    def _merge(self,groups,health,total_rows):
        old=reuse if isinstance(reuse:=getattr(self,'_merge_previous_doc',None),dict) else self._doc();self._merge_previous_doc=None  # Unchanged synchro parse
        old_by_id={x.get('id'):x for x in old.get('games',[]) if x.get('id')}
        library_rows=self.library.list()
        library_by_catalog,library_by_source=self._library_indexes(library_rows)
        claimed_ids=set();absorbed_ids=set();migrations={}
        old_by_source={}
        for og in old.get('games',[]):
            for osrc in og.get('sources') or []:
                ids=[str(osrc.get('id') or ''),*[str(a or '') for a in (osrc.get('alias_source_ids') or [])]]
                for sid in ids:
                    key=(str(osrc.get('provider') or ''),sid)
                    if key[0] and key[1]:old_by_source.setdefault(key,[]).append(og)
        groups=self._precollapse_verified_groups(groups,old_by_source)
        games=[];sort_keys={}
        for ident,sources in groups.items():
            raw_sources=list(sources or [])
            natural_cid=stable_catalog_id(ident)
            candidates=[]
            direct=old_by_id.get(natural_cid)
            if direct:candidates.append(direct)
            # Match every current source id before exact-payload dedupe so an older duplicate
            # row can still be absorbed/migrated into the canonical game.
            for src in raw_sources:
                ids=[str(src.get('id') or ''),*[str(a or '') for a in (src.get('alias_source_ids') or [])]]
                for sid in ids:
                    for hit in old_by_source.get((str(src.get('provider') or ''),sid),[]):
                        if hit not in candidates:candidates.append(hit)
            sources=self._dedupe_exact_sources(raw_sources)
            prev,aliases=self._coalesce_previous(candidates)
            cid=prev.get('id') or natural_cid
            # Two genuinely distinct identities may still point at one legacy row after a
            # parser split. Only one can keep the old id; the next gets its natural id.
            if cid in claimed_ids:
                cid=natural_cid if natural_cid not in claimed_ids else f'{natural_cid}-{len(claimed_ids)}'
                prev=dict(old_by_id.get(cid) or {})
                aliases=[old_by_id[cid]] if cid in old_by_id else []
            claimed_ids.add(cid)
            retired=[]
            for alias in aliases:
                aid=str(alias.get('id') or '')
                if aid and aid!=cid:
                    absorbed_ids.add(aid);migrations[aid]=cid;retired.append(aid)
            fresh_title,_=select_fresh_title(ident,sources,cid)
            # Legacy renames (source_title, no title_origin) stay unless visibly polluted.
            origin=str(prev.get('title_origin') or '').strip().casefold();old_title=' '.join(str(prev.get('title') or '').split())
            mapped=origin in {'steam','steamgriddb','manual','igdb','pcgamingwiki','external'} or (not origin and bool(prev.get('source_title')) and clean_canonical_title(old_title)==old_title)
            title=prev.get('title') if mapped and prev.get('title') else fresh_title
            desc=max([str(s.get('description') or '') for s in sources]+[''],key=len)
            lib=self._library_for_indexed(cid,sources,library_by_catalog,library_by_source)
            versions=[]
            for source in sources:
                v=str(source.get('version') or '')
                if v and v not in versions:versions.append(v)
            source_enrichment=self._source_enrichment(sources,title)
            previous_enrichment=dict(prev.get('enrichment') or {})
            # Recompute old source-only projections so an earlier `any(True)` capability
            # aggregation cannot survive forever in catalog.json after the safer
            # consensus rule is installed. Steam/IGDB/manual enrichments are preserved.
            enrichment=self._projection_again(source_enrichment,previous_enrichment) if str(previous_enrichment.get('metadata_source') or '').casefold()=='source' else (previous_enrichment or source_enrichment)
            external_ids=self._consensus_external_ids(sources)
            store_appid=prev.get('store_appid') or next((source.get('steam_appid') for source in sources if source.get('steam_appid')),None)
            source_sgdb=external_ids.get('steamgriddb_game_id') or external_ids.get('sgdb_game_id') or external_ids.get('steamgriddb')
            # Exact Steam assets and existing/manual choices retain their priority.
            artwork={**self._best_art(sources), **self._steam_cdn_art(store_appid), **dict(prev.get('artwork') or {})}
            from .artwork_roles import metadata_for_urls
            artwork_meta=metadata_for_urls(artwork,[prev,*sources])
            item={
                'id':cid,'identity':ident,'title':title,'description':desc,
                'artwork':artwork,**({'artwork_meta':artwork_meta} if artwork_meta else {}),'sources':self._persist_sources(sources),'source_count':len(sources),
                'versions':versions,'installed':bool(lib),'installed_game_id':lib.get('id') if lib else None,
                'installed_version':effective_game_version(lib) if lib else None,
                'installed_source':lib.get('catalog_provider') or lib.get('source') if lib else None,
                'installed_source_id':lib.get('catalog_source_id') if lib else None,
                'installed_origin_source':lib.get('origin_source') if lib else None,
                'steam_appid':prev.get('steam_appid') or (lib.get('steam_appid') if lib else None),
                'store_appid':store_appid,
                'external_ids':external_ids,'igdb_id':external_ids.get('igdb_id') or enrichment.get('igdb_id'),
                'enrichment':enrichment,
                'playtime_seconds':int(prev.get('playtime_seconds') or 0),'last_played':prev.get('last_played'),
                'launch_failures':int(prev.get('launch_failures') or 0),'stale':False,
                'identity_unreliable':bool(sources) and all(bool(source.get('identity_unreliable')) for source in sources),
                'adopted_shortcut':bool((lib or {}).get('adopted_shortcut') or prev.get('adopted_shortcut')),
                'adopted_external':bool((lib or {}).get('adopted_external') or prev.get('adopted_external')),
                'adopted_version_method':(lib or {}).get('adopted_version_method') or prev.get('adopted_version_method'),
                'created_at':prev.get('created_at') or int(time.time()),'updated_at':int(time.time()),**self._presence_fields(lib),
            }
            for k in ('source_title','title_origin','title_match_score','sgdb_game_id','retired_steam_appids','retired_store_appids','artwork_manual'):
                if prev.get(k) not in (None,'',[]):item[k]=_jcopy(prev.get(k))
            if not item.get('sgdb_game_id') and str(source_sgdb or '').isdigit():item['sgdb_game_id']=str(source_sgdb)
            retired_catalog={str(x) for x in (prev.get('retired_catalog_ids') or []) if str(x or '') and str(x)!=cid}
            retired_catalog.update(str(x) for x in retired if str(x or '') and str(x)!=cid)
            if retired_catalog:
                item['retired_catalog_ids']=sorted(retired_catalog)
                for old_id in retired_catalog:migrations.setdefault(old_id,cid)
            apply_installed_identity(item,lib)
            self._project_update_state(item)
            games.append(item);sort_keys[str(cid)]=sort_key(title)  # As the title is read, not as it is matched
            # The merge runs in a worker thread, but a long pure-Python loop still
            # competes for the GIL with Decky's asyncio thread. Cooperatively yield
            # every small batch so controller/RPC tasks remain responsive on 10k+ feeds.
            if not (len(games) & 15):
                self._ensure_merge_running();time.sleep(0.0005)
        # Preserve new Store selections during older syncs; absorbed aliases stay retired.
        current={g['id'] for g in games}
        for prev in old.get('games',[]):
            pid=str(prev.get('id') or '')
            if pid in absorbed_ids:continue
            if prev.get('id') not in current:
                p=dict(prev);p['stale']=not retain_store_selection(self.providers,prev);self._apply_installed(p,self._library_for_indexed(p.get('id'),p.get('sources') or [],library_by_catalog,library_by_source))
                # Remember when the entry first disappeared so old-source residue can be
                # cleaned safely after a retention window instead of living forever.
                if p['stale']:p['stale_since']=int(prev.get('stale_since') or time.time())
                else:p.pop('stale_since',None)
                games.append(p)
                sort_keys[pid]=sort_key(p.get('title'))
                if not (len(games) & 31):
                    self._ensure_merge_running();time.sleep(0)
        # Large source sets can contain >10k games. The sort itself is bounded but
        # explicitly yield around it so Decky's event-loop thread gets a scheduling
        # point between the rebuild loop and delta projection.
        time.sleep(0.002);games.sort(key=lambda x:sort_keys.get(str(x.get('id') or ''),''));time.sleep(0.002)
        merged_doc={'games':games};coalesced=self._coalesce_external_duplicates(merged_doc);games=merged_doc['games'];migrations.update(coalesced.get('migrations') or {})
        # Steam catalogue mode used to resynchronise *every* shortcut after every provider
        # refresh. On large catalogues that means thousands of SteamClient RPCs even when
        # nothing visible changed. Return a compact delta so the frontend touches only rows
        # whose Steam-side title/artwork/launcher identity can actually have changed.
        def steam_signature(g):
            if not isinstance(g,dict):return None
            return (
                str(g.get('title') or ''),
                bool(g.get('installed')), str(g.get('installed_game_id') or ''),
                int(g.get('steam_appid') or 0), bool(g.get('adopted_shortcut')),
                bool(g.get('stale')), bool(g.get('identity_unreliable')),
                dict(g.get('artwork') or {}),
                tuple(sorted(int(x) for x in (g.get('retired_steam_appids') or []) if str(x).isdigit())),
            )
        old_steam={}
        for index,g in enumerate(old.get('games',[]),1):
            if isinstance(g,dict) and g.get('id'):
                old_steam[str(g.get('id') or '')]=steam_signature(g)
            if not (index & 31):
                time.sleep(0.0005)
        steam_changed_ids=[]
        for index,g in enumerate(games,1):
            gid=str(g.get('id') or '')
            if old_steam.get(gid)!=steam_signature(g):
                steam_changed_ids.append(gid)
            if not (index & 31):
                time.sleep(0.0005)
        doc={'schema':self.SCHEMA,'source_model_revision':self.SOURCE_MODEL_REVISION,'synced_at':int(time.time()),'games':games,'providers':health,'stats':{'providers':len(health),'rows':total_rows,'games':len(games)}}
        # Cancel immediately before the persistent catalog/library commit.
        self._ensure_merge_running()
        # Teardown drains this short commit barrier after setting cancel_event. If a
        # commit is already active, stop waits for it to finish; otherwise the worker
        # observes cancellation inside the barrier and cannot write after stop returns.
        with self.commit_lock:
            self._ensure_merge_running()
            self.store.save(doc)
            migration_error=self._remap_library_after_catalog(migrations)
        out={'ok':True,**doc['stats'],'synced_at':doc['synced_at'],'providers':health,'migrated_duplicates':len(absorbed_ids),'steam_changed_ids':steam_changed_ids,'steam_changed':len(steam_changed_ids)}
        if migration_error:out['library_migration_error']=migration_error
        self._last_merged_doc=doc  # _merge_locked prunes this in-memory doc (no 18 MB disk re-parse)
        release_owned(old_by_source,old_by_id,old_steam,sort_keys,old.get('games'),old)  # In slices, not at return
        return out
