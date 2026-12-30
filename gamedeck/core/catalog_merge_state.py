"""Historical identity/source helpers for catalogue merge.

Kept separate from the merge transaction so identity migration, exact-payload
deduplication and library indexing can be tested without growing the persistence
path back into a monolith.
"""
from .i18n import tr


class CatalogMergeStateMixin:
    def _ensure_merge_running(self):
        ev=getattr(self,'cancel_event',None)
        if ev is not None and ev.is_set():raise RuntimeError(tr('Synchronisation interrompue par arrêt du Catalogue', 'Synchronisation interrupted: the Catalog is shutting down'))

    @staticmethod
    def _safe_int(value):
        try:return int(value or 0)
        except (TypeError,ValueError):return 0

    @classmethod
    def _previous_rank(cls,g):
        """Prefer the old row that carries the most user/Steam state during identity migration.

        Parser improvements can collapse several former title identities into one game.  The
        canonical row must be the one with the strongest user mapping, not simply the first row
        encountered in catalog.json.
        """
        origin=str(g.get('title_origin') or '')
        origin_rank={'manual':4,'steam':3,'steamgriddb':2}.get(origin,0)
        try:score=float(g.get('title_match_score') or (g.get('enrichment') or {}).get('match_score') or 0)
        except Exception:score=0.0
        return (
            origin_rank,
            1 if g.get('installed') else 0,
            1 if g.get('steam_appid') else 0,
            1 if g.get('store_appid') else 0,
            score,
            0 if g.get('stale') else 1,
            cls._safe_int(g.get('last_played')),
            cls._safe_int(g.get('updated_at')),
        )

    @classmethod
    def _coalesce_previous(cls, rows):
        """Merge metadata from duplicate historical rows without losing the best mapping.

        This is intentionally conservative: sources are *not* combined here (the current feed is
        authoritative), while user/Steam metadata is inherited.  Conflicting old Steam AppIDs are
        retained as diagnostic ``retired_*`` lists instead of being silently discarded.
        """
        uniq=[];seen=set()
        for row in rows or []:
            if not isinstance(row,dict):continue
            key=str(row.get('id') or '') or f'@{id(row)}'
            if key in seen:continue
            seen.add(key);uniq.append(row)
        if not uniq:return {},[]
        best=max(uniq,key=cls._previous_rank)
        out=dict(best)
        # Fill missing state from the other historical aliases.
        for row in sorted(uniq,key=cls._previous_rank,reverse=True):
            for k in ('steam_appid','store_appid','sgdb_game_id','source_title','title_origin','title_match_score','last_played'):
                if out.get(k) in (None,'',0) and row.get(k) not in (None,'',0):out[k]=row.get(k)
            if not out.get('enrichment') and row.get('enrichment'):out['enrichment']=dict(row.get('enrichment') or {})
            art=dict(row.get('artwork') or {});art.update(dict(out.get('artwork') or {}));out['artwork']=art
            if row.get('artwork_manual'):out['artwork_manual']=sorted(set(out.get('artwork_manual') or [])|set(row.get('artwork_manual') or []))
            out['playtime_seconds']=max(cls._safe_int(out.get('playtime_seconds')),cls._safe_int(row.get('playtime_seconds')))
            out['launch_failures']=max(cls._safe_int(out.get('launch_failures')),cls._safe_int(row.get('launch_failures')))
            out['adopted_shortcut']=bool(out.get('adopted_shortcut') or row.get('adopted_shortcut'))
            out['adopted_external']=bool(out.get('adopted_external') or row.get('adopted_external'))
            out['steam_native_link']=bool(out.get('steam_native_link') or row.get('steam_native_link'))
            if not out.get('adopted_version_method') and row.get('adopted_version_method'):out['adopted_version_method']=row.get('adopted_version_method')
            ca=[cls._safe_int(x) for x in (out.get('created_at'),row.get('created_at')) if cls._safe_int(x)]
            if ca:out['created_at']=min(ca)
        chosen_steam=cls._safe_int(out.get('steam_appid'))
        chosen_store=cls._safe_int(out.get('store_appid'))
        retired_steam=sorted({cls._safe_int(r.get('steam_appid')) for r in uniq if cls._safe_int(r.get('steam_appid')) and cls._safe_int(r.get('steam_appid'))!=chosen_steam})
        retired_store=sorted({cls._safe_int(r.get('store_appid')) for r in uniq if cls._safe_int(r.get('store_appid')) and cls._safe_int(r.get('store_appid'))!=chosen_store})
        if retired_steam:out['retired_steam_appids']=retired_steam
        else:out.pop('retired_steam_appids',None)
        if retired_store:out['retired_store_appids']=retired_store
        else:out.pop('retired_store_appids',None)
        return out,uniq

    @staticmethod
    def _dedupe_exact_sources(sources):
        """Collapse exact payload duplicates while retaining historical source aliases.

        The real Hydra feed contains duplicate BTIH rows under slightly different titles.
        They are one downloadable payload, not two install choices. Keep the first rich row,
        merge search metadata, and retain all source ids so installed/library migrations still
        recognize older aliases.
        """
        out=[];by_fp={}
        for src in sources or []:
            row=dict(src)
            fp=str(row.get('transport_fingerprint') or '')
            variant='hypervisor' if str(row.get('release_variant') or '').strip().casefold()=='hypervisor' else 'standard'
            if fp:fp=f'{variant}|{fp}'
            if not fp:
                out.append(row);continue
            prev=by_fp.get(fp)
            if prev is None:
                aliases=list(dict.fromkeys(str(x) for x in (row.get('alias_source_ids') or []) if str(x)))
                if aliases:row['alias_source_ids']=aliases
                else:row.pop('alias_source_ids',None)   # No empty list per persisted source
                by_fp[fp]=row;out.append(row);continue
            aliases=list(prev.get('alias_source_ids') or [])
            for sid in [row.get('id'),*(row.get('alias_source_ids') or [])]:
                sid=str(sid or '')
                if sid and sid!=str(prev.get('id') or '') and sid not in aliases:aliases.append(sid)
            if aliases:prev['alias_source_ids']=aliases
            # Preserve alternate names for search/matching without exposing a duplicate source.
            searches=list(prev.get('search_titles') or [])
            for val in [row.get('title'),row.get('identity_title'),row.get('release_title'),*(row.get('search_titles') or [])]:
                val=str(val or '').strip()
                if val and val.casefold() not in {str(x).casefold() for x in searches}:searches.append(val)
            if searches:prev['search_titles']=searches
            if not prev.get('version') and row.get('version'):prev['version']=row.get('version')
            if len(str(row.get('description') or ''))>len(str(prev.get('description') or '')):prev['description']=row.get('description')
        return out

    @staticmethod
    def _verified_external_key(game):
        """Strong cross-sync identity used only after a previous external match.

        Provider titles are deliberately *not* fuzzy-merged here.  A Steam AppID is
        authoritative; a SteamGridDB id is accepted only after the same high score used
        by the duplicate coalescer.  This keeps a duplicate that was already proven and
        merged from splitting again on the next manifest refresh.
        """
        if not isinstance(game,dict):return None
        try:store_id=int(game.get('store_appid') or 0)
        except (TypeError,ValueError):store_id=0
        if store_id:return ('steam',store_id)
        sg=str(game.get('sgdb_game_id') or '').strip()
        try:score=float(game.get('title_match_score') or 0)
        except (TypeError,ValueError):score=0.0
        if sg and score>=.94:return ('sgdb',sg)
        return None

    def _precollapse_verified_groups(self,groups,old_by_source):
        """Keep externally-proven aliases merged across future provider refreshes.

        ``_coalesce_external_duplicates`` runs when metadata proves that two historical
        rows are the same game.  The next provider sync rebuilds title identities from
        scratch, so without this step those same sources could split again.  We join only
        groups that resolve to one *strong* old external key (or one explicit current
        Steam AppID); ambiguous/conflicting groups remain untouched.
        """
        if not old_by_source:
            # First sync / no historical source aliases: there is nothing external to
            # reconcile, so avoid an O(all current sources) pass before the real merge.
            return groups
        buckets={};order=[]
        for ident,raw in (groups or {}).items():
            sources=list(raw or []);keys=set()
            for src in sources:
                try:aid=int(src.get('steam_appid') or 0)
                except (TypeError,ValueError):aid=0
                if aid:keys.add(('steam',aid))
                ids=[str(src.get('id') or ''),*[str(a or '') for a in (src.get('alias_source_ids') or [])]]
                for sid in ids:
                    if not sid:continue
                    for old in old_by_source.get((str(src.get('provider') or ''),sid),[]):
                        key=self._verified_external_key(old)
                        if key:keys.add(key)
            anchor=('external',next(iter(keys))) if len(keys)==1 else ('identity',str(ident))
            if anchor not in buckets:
                buckets[anchor]=[str(ident),[]];order.append(anchor)
            buckets[anchor][1].extend(sources)
        return {buckets[a][0]:buckets[a][1] for a in order}

    @staticmethod
    def _library_indexes(rows):
        """Index one library snapshot for the whole catalogue merge.

        The old merge called ``self.library.list()`` once per catalogue game. On a
        large feed that repeatedly loaded/locked the same persistent store and made
        merge cost scale with catalogue_size × library_load.
        """
        by_catalog={}
        by_source={}
        for row in rows or []:
            if not isinstance(row,dict):
                continue
            cid=str(row.get('catalog_id') or '')
            if cid and cid not in by_catalog:
                by_catalog[cid]=row
            provider=str(row.get('catalog_provider') or '')
            sid=str(row.get('catalog_source_id') or '')
            if provider and sid and (provider,sid) not in by_source:
                by_source[(provider,sid)]=row
        return by_catalog,by_source

    @classmethod
    def _library_for_indexed(cls,catalog_id,sources,by_catalog,by_source):
        exact=by_catalog.get(str(catalog_id or ''))
        if exact:
            return exact
        for ref in cls._source_refs(sources):
            hit=by_source.get(ref)
            if hit:
                return hit
        return None
