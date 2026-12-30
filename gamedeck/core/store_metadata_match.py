"""Steam title matching, suggestions and metadata hydration."""
import asyncio
import difflib

from .release_metadata import match_title_variant, normalize_match_name, numeric_title_tokens
from .store_metadata_shared import StoreRateLimited
from .redaction import redact_text
from .metadata_identity import metadata_search_titles
from .title_scripts import foreign_key
from .i18n import tr


class StoreMatchMixin:
    @staticmethod
    def _score(target,candidate):
        raw_target=str(target or '').strip();raw_candidate=str(candidate or '').strip()
        a=normalize_match_name(match_title_variant(raw_target));b=normalize_match_name(match_title_variant(raw_candidate))
        # A title with no Latin word is the same game only under the very same letters. Reduced to ASCII,
        # « 勇者斗恶龙 2 » and « 最终幻想 2 » were both « 2 » and scored 1.0; « 导演模拟器 » was nothing and scored 0.
        ka,kb=foreign_key(raw_target,a),foreign_key(raw_candidate,b)
        if ka or kb:return 1.0 if ka==kb else 0.0
        if not a or not b:return 0.0
        if a==b:return 1.0
        # Steam names N++ as "N++ (NPLUSPLUS)". For a plus-bearing target, the exact
        # literal title followed only by a parenthetical alias is an exact identity, not
        # a loose containment match. Keep this narrow so "Game" != "Game (Demo)".
        if '+' in raw_target and raw_candidate.casefold().startswith(raw_target.casefold()+' (') and raw_candidate.endswith(')'):
            return 1.0
        na=numeric_title_tokens(a);nb=numeric_title_tokens(b)
        if (na or nb) and na!=nb:return 0.25
        at=set(a.split());bt=set(b.split())
        jac=len(at&bt)/max(1,len(at|bt));seq=difflib.SequenceMatcher(None,a,b).ratio();contain=0.0
        if a in b or b in a:
            short=min(len(a),len(b));long=max(len(a),len(b));contain=0.82+0.16*(short/max(1,long))
            if (at<bt or bt<at) and any(len(x)>2 for x in (at^bt)):contain=max(0.0,contain-.08)
        return round(max(seq*0.72+jac*0.28,contain),4)

    def _queries(self,e):
        # Provider queries use a search-only identity layer. Catalogue/display
        # names remain untouched, while Build/+Online/GOTY/Premium transport labels no
        # longer poison Steam autocomplete.
        return metadata_search_titles(e,8)

    def _search_queries(self,e,targets=None):
        """Order bulk Store queries from cleanest to most literal.

        Release/catalog titles frequently end in an edition/anniversary suffix. Querying
        the stripped variant first both improves accuracy and lets many entries stop after
        one request; the literal form remains the fallback for genuinely named editions.
        """
        targets=list(targets or self._queries(e))
        out=[]
        def add(v):
            v=str(v or '').strip()
            if v and v.casefold() not in {x.casefold() for x in out}:out.append(v)
        for raw in targets:
            add(match_title_variant(raw))
        for raw in targets:
            add(raw)
        return out[:8]

    async def suggestions(self,catalog_id,entry=None,use_local_index=True,bulk_fast=False):
        e=entry if isinstance(entry,dict) else await asyncio.to_thread(self.catalog.get,catalog_id)
        if not e:return {'ok':False,'error':'Catalog entry not found'}
        if e.get('identity_unreliable'):
            return {'ok':False,'matched':False,'unreliable_identity':True,'error':tr('Identité source insuffisante pour une association Steam automatique', 'Source identity not enough for an automatic Steam match')}
        targets=self._queries(e);search_queries=self._search_queries(e,targets);found={}
        if use_local_index:
            try:
                local=await asyncio.to_thread(self.local_exact,e)
            except Exception as ex:
                local=None;await asyncio.to_thread(self.logs.add,'warning',f'Steam app-list index: {ex}')
            if local:
                return {'ok':True,'title':e.get('title'),'queries':targets,'suggestions':[local],'local_index':True}
        try:
            # Interactive matching may try a second alias. Massive background scans use
            # only the cleanest query: a second Store request per unresolved row doubles
            # a 4k-title pass for little gain, while SGDB/IGDB remain fallbacks.
            stop_score=.96 if bulk_fast else .97
            query_limit=1 if bulk_fast else 2
            for query in search_queries[:query_limit]:
                rows=await asyncio.to_thread(self._search,query)
                for item in rows:
                    aid=int(item['id']);score=max(self._score(t,item.get('name','')) for t in targets)
                    prev=found.get(aid);row={'app_id':aid,'name':item.get('name'),'score':score,'query':query,'tiny_image':item.get('tiny_image') or ''}
                    if not prev or score>prev['score']:found[aid]=row
                if found and max(x['score'] for x in found.values())>=stop_score:break
        except StoreRateLimited as ex:
            return {'ok':False,'rate_limited':True,'retry_after':ex.retry_after,'error':redact_text(ex)}
        except Exception as ex:
            await asyncio.to_thread(self.logs.add,'error',f'store search {e.get("title")}: {redact_text(ex)}')
            return {'ok':False,'error':redact_text(ex)}
        rows=sorted(found.values(),key=lambda x:x['score'],reverse=True)[:8]
        return {'ok':True,'title':e.get('title'),'queries':search_queries,'suggestions':rows}

    async def auto_match(self,catalog_id,min_score=0.86,hydrate=True,persist=True,entry=None,use_local_index=True,bulk_fast=False):
        s=await self.suggestions(catalog_id,entry=entry,use_local_index=use_local_index,bulk_fast=bulk_fast)
        if not s.get('ok'):return s
        rows=s.get('suggestions') or []
        if not rows:return {'ok':False,'matched':False,'error':tr('Aucun résultat Steam', 'No Steam result'),'suggestions':[]}
        best=rows[0]
        if float(best.get('score') or 0)<float(min_score):
            return {'ok':True,'matched':False,'needs_review':True,'best':best,'suggestions':rows}
        match={'name':best['name'],'match_method':'auto','match_score':best['score'],'match_query':best['query'],'matched_name':best['name']}
        # Persist the official name/AppID first. Even if metadata hydration is rate-limited,
        # the catalogue mapping remains useful and can already use predictable Steam CDN art.
        art=self.cdn_artwork(best['app_id'])
        if best.get('tiny_image'):art['header']=best['tiny_image']
        if persist:
            await asyncio.to_thread(self.catalog.set_enrichment,catalog_id,best['app_id'],match,art)
        if not hydrate:
            return {'ok':True,'matched':True,'store_appid':best['app_id'],'metadata':match,'artwork':art,'hydrated':False,'local_index':bool(best.get('local_index'))}
        if not persist:
            return {'ok':True,'matched':True,'store_appid':best['app_id'],'metadata':match,'artwork':art,'hydrated':False,'local_index':bool(best.get('local_index'))}
        r=await self.enrich(catalog_id,best['app_id'],match)
        if r.get('rate_limited'):
            return {'ok':True,'matched':True,'store_appid':best['app_id'],'metadata':match,'artwork':self.cdn_artwork(best['app_id']),'metadata_deferred':True,'retry_after':r.get('retry_after')}
        return r

    async def enrich(self,catalog_id,app_id=None,match=None,entry=None,persist=True):
        e=entry if isinstance(entry,dict) else await asyncio.to_thread(self.catalog.get,catalog_id)
        if not e:return {'ok':False,'error':'Catalog entry not found'}
        aid=int(app_id or e.get('store_appid') or 0)
        if not aid:return {'ok':False,'error':tr('Ce jeu n’a pas de page Steam connue', 'This game has no known Steam page')}
        try:doc=await asyncio.to_thread(self._fetch,aid)
        except StoreRateLimited as ex:return {'ok':False,'rate_limited':True,'retry_after':ex.retry_after,'error':redact_text(ex)}
        except Exception as ex:
            await asyncio.to_thread(self.logs.add,'error',f'store metadata {aid}: {ex}')
            return {'ok':False,'error':redact_text(ex)}
        node=doc.get(str(aid),{}) if isinstance(doc,dict) else {}
        if not node.get('success') or not isinstance(node.get('data'),dict):return {'ok':False,'error':'Steam storefront returned no metadata'}
        d=node['data'];match=dict(match or {})
        if not match:match={'match_method':'manual','match_score':1.0,'matched_name':d.get('name') or ''}
        meta={'store_appid':aid,'metadata_source':'steam','store_metadata_complete':True,
          'name':d.get('name'),'description':d.get('short_description') or '',
          'developers':d.get('developers') or [],'publishers':d.get('publishers') or [],
          'genres':[x.get('description') for x in d.get('genres',[]) if isinstance(x,dict) and x.get('description')],
          'release_date':(d.get('release_date') or {}).get('date',''),'required_age':d.get('required_age',0),
          'screenshots':[x.get('path_full') for x in d.get('screenshots',[]) if isinstance(x,dict) and x.get('path_full')],**match}
        art=self.cdn_artwork(aid)
        # Keep Steam's *library* assets for cover/hero/logo. Storefront `background`
        # and `capsule_image*` have different aspect ratios and caused blurry/cropped
        # non-Steam library art. header_image is the correct wide/header semantic.
        if d.get('header_image'):art['header']=d['header_image']
        if persist:await asyncio.to_thread(self.catalog.set_enrichment,catalog_id,aid,meta,art)
        return {'ok':True,'matched':True,'store_appid':aid,'metadata':meta,'artwork':art}
