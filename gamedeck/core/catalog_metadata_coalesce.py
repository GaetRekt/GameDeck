import time

from .catalog_common import _jcopy, sort_key
from .redaction import redact_text

class CatalogMetadataCoalesceMixin:
    def _coalesce_external_duplicates(self,d):
        """Collapse rows proven to represent the same external game.

        Title heuristics intentionally remain conservative during provider sync.  Once
        two rows independently resolve to the same Steam AppID (or the same high-
        confidence SteamGridDB game id), however, keeping two GameDeck shortcuts is a
        false duplicate.  This pass merges those rows while retaining every source and
        records obsolete GameDeck shortcut AppIDs for safe frontend cleanup.

        Two *different installed* library rows are never auto-collapsed: that can be a
        deliberate side-by-side install and requires human choice.
        """
        games=[g for g in (d.get('games') or []) if isinstance(g,dict)]
        buckets={}
        for g in games:
            try:store_id=int(g.get('store_appid') or 0)
            except (TypeError,ValueError):store_id=0
            if store_id:
                buckets.setdefault(('steam',store_id),[]).append(g)
                continue
            sg=str(g.get('sgdb_game_id') or '').strip()
            try:score=float(g.get('title_match_score') or 0)
            except (TypeError,ValueError):score=0.0
            if sg and score>=.94:
                buckets.setdefault(('sgdb',sg),[]).append(g)
        absorbed=set();migrations={};canonical_ids=set()
        now=int(time.time())
        for key,rows in buckets.items():
            rows=[x for x in rows if str(x.get('id') or '') not in absorbed]
            if len(rows)<2:continue
            installed_ids={str(x.get('installed_game_id') or '') for x in rows if x.get('installed') and x.get('installed_game_id')}
            if len(installed_ids)>1:
                # Do not destroy deliberate side-by-side installations.
                continue
            best=max(rows,key=self._previous_rank)
            cid=str(best.get('id') or '')
            if not cid:continue
            canonical_ids.add(cid)
            all_sources=[]
            for row in rows:all_sources.extend(row.get('sources') or [])
            sources=self._dedupe_exact_sources(all_sources)
            best['sources']=sources;best['source_count']=len(sources)
            versions=[]
            for src in sources:
                v=str(src.get('version') or '')
                if v and v not in versions:versions.append(v)
            best['versions']=versions
            best['description']=max([str(x.get('description') or '') for x in rows]+[str(best.get('description') or '')],key=len)
            # Fill missing art from aliases, never overwrite the canonical row's selected/custom artwork.
            art={}
            for row in rows:
                for k,v in (row.get('artwork') or {}).items():
                    if k in {'cover','hero','logo','header','icon'} and v and not art.get(k):art[k]=v
            art.update({k:v for k,v in (best.get('artwork') or {}).items() if v})
            # A duplicate row may be the one on which the user explicitly selected SGDB
            # artwork. Preserve both the lock and its value when that alias is absorbed.
            manual={}
            for row in sorted(rows,key=self._previous_rank,reverse=True):
                locks=set(row.get('artwork_manual') or [])
                ra=dict(row.get('artwork') or {})
                for k in locks:
                    if k in {'cover','hero','logo','header','icon'} and ra.get(k) and k not in manual:manual[k]=ra[k]
            art.update(manual);best['artwork']=art
            if manual:best['artwork_manual']=sorted(manual)
            # Pick the richest enrichment if the canonical row has only source
            # fallback metadata and an alias already has full Steam details.
            def enrich_rank(row):
                e=row.get('enrichment') if isinstance(row.get('enrichment'),dict) else {}
                origin={'manual':4,'steam':3,'steamgriddb':2}.get(str(row.get('title_origin') or ''),0)
                richness=sum(bool(e.get(k)) for k in ('description','genres','developers','publishers','screenshots','release_date'))
                return (origin,richness,len(str(e.get('description') or '')))
            richest=max(rows,key=enrich_rank)
            if enrich_rank(richest)>enrich_rank(best):best['enrichment']=_jcopy(richest.get('enrichment') or {})
            if not best.get('enrichment'):best['enrichment']=self._source_enrichment(sources,best.get('title'))
            from .catalog_join_state import carry_played;carry_played(best,rows)   # its shortcut and its hours
            retired_catalog=set(best.get('retired_catalog_ids') or [])
            retired_steam={int(x) for x in (best.get('retired_steam_appids') or []) if str(x).isdigit()}-{self._safe_int(best.get('steam_appid'))}
            retired_store={int(x) for x in (best.get('retired_store_appids') or []) if str(x).isdigit()}
            for row in rows:
                rid=str(row.get('id') or '')
                if rid and rid!=cid:
                    absorbed.add(rid);migrations[rid]=cid;retired_catalog.add(rid)
                    try:old_sid=int(row.get('steam_appid') or 0)
                    except (TypeError,ValueError):old_sid=0
                    try:old_store=int(row.get('store_appid') or 0)
                    except (TypeError,ValueError):old_store=0
                    if old_sid and old_sid!=int(best.get('steam_appid') or 0):retired_steam.add(old_sid)
                    if old_store and old_store!=int(best.get('store_appid') or 0):retired_store.add(old_store)
                for old in row.get('retired_catalog_ids') or []:
                    if str(old or '') and str(old)!=cid:retired_catalog.add(str(old))
                for old in row.get('retired_steam_appids') or []:
                    try:
                        old=int(old)
                        if old and old!=int(best.get('steam_appid') or 0):retired_steam.add(old)
                    except (TypeError,ValueError):pass
            if retired_catalog:best['retired_catalog_ids']=sorted(retired_catalog)
            if retired_steam:best['retired_steam_appids']=sorted(retired_steam)
            if retired_store:best['retired_store_appids']=sorted(retired_store)
            best['stale']=all(bool(x.get('stale')) for x in rows)
            best['created_at']=min(int(x.get('created_at') or now) for x in rows)
            best['updated_at']=now

        historical_migrations={}
        for row in games:
            cid=str(row.get('id') or '')
            if not cid:continue
            for old in row.get('retired_catalog_ids') or []:
                old=str(old or '')
                if old and old!=cid:historical_migrations.setdefault(old,cid)
        if not absorbed:
            return {'merged':0,'migrations':historical_migrations,'canonical_ids':[]}
        migrations={**historical_migrations,**migrations}
        d['games']=[g for g in games if str(g.get('id') or '') not in absorbed]
        # Do not mutate library.json here: callers persist catalog.json first.  This
        # keeps a catalog write failure from leaving library ownership pointed at an ID
        # that never committed.  Historical retired IDs stay in the catalogue so a
        # failed library remap can be retried by the next metadata/sync pass.
        for cid in canonical_ids:
            row=next((g for g in d['games'] if str(g.get('id') or '')==cid),None)
            if row:
                for old in row.get('retired_catalog_ids') or []:
                    if str(old or '') and str(old)!=cid:migrations.setdefault(str(old),cid)
        by_id={str(g.get('id') or ''):g for g in d['games']}
        for cid in canonical_ids:
            g=by_id.get(cid)
            if not g:continue
            self._apply_installed(g,self._library_for(cid,g.get('sources') or []))
        d['games'].sort(key=lambda x:sort_key(x.get('title')))
        return {'merged':len(absorbed),'migrations':migrations,'canonical_ids':sorted(canonical_ids)}

    def _remap_library_after_catalog(self,migrations):
        mapping={str(k):str(v) for k,v in dict(migrations or {}).items() if k and v and str(k)!=str(v)}
        if not mapping:return ''
        try:
            remap=getattr(self.library,'remap_catalog_ids',None)
            if callable(remap):remap(mapping)
            else:
                for row in self.library.list():
                    if str(row.get('catalog_id') or '') in mapping:self.library.merge(row.get('id'),{'catalog_id':mapping[str(row.get('catalog_id'))]})
            return ''
        except Exception as exc:
            error=redact_text(exc)
            if self.logs:self.logs.add('error',f'catalog library migration pending: {error}')
            return error
