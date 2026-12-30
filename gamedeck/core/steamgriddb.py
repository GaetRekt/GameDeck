import difflib
import threading
import time
import urllib.error
import urllib.parse
from .secure_fetch import fetch_json
from .redaction import redact_text
from .title_scripts import foreign_key
from .release_metadata import normalize_match_name, match_title_variant, numeric_title_tokens
from .metadata_identity import metadata_search_titles, artwork_search_titles
from .i18n import tr

BASE='https://www.steamgriddb.com/api/v2'

def _score(a,b):
    raw_a,raw_b=a,b
    a=normalize_match_name(match_title_variant(a));b=normalize_match_name(match_title_variant(b))
    ka,kb=foreign_key(raw_a,a),foreign_key(raw_b,b)  # No Latin word — the same game only under the same letters
    if ka or kb:return 1.0 if ka==kb else 0.0
    if not a or not b:return 0.0
    if a==b:return 1.0
    na,nb=numeric_title_tokens(a),numeric_title_tokens(b)
    if (na or nb) and na!=nb:return .25
    sa,sb=set(a.split()),set(b.split());jac=len(sa&sb)/max(1,len(sa|sb));seq=difflib.SequenceMatcher(None,a,b).ratio()
    return round(max(seq*.75+jac*.25, .9 if (a in b or b in a) and min(len(a),len(b))/max(len(a),len(b))>.8 else 0),4)

class SteamGridDBService:
    MIN_INTERVAL=.45
    MAX_CACHE=768
    def __init__(self,settings,logs):
        self.settings=settings;self.logs=logs;self._cache={};self._lock=threading.Lock();self._last=0.0;self._cooldown=0.0
    def _key(self):return str(self.settings.get().get('steamgriddb_api_key') or '').strip()
    def status(self):
        key=self._key();return {'ok':True,'configured':bool(key),'masked':'********' if key else ''}
    def _put_cache(self,url,data):
        if len(self._cache)>=self.MAX_CACHE:self._cache.clear()
        self._cache[url]=data
    def _get(self,path,params=None):
        key=self._key()
        if not key:raise RuntimeError(tr('Clé SteamGridDB non configurée dans le Catalogue', 'SteamGridDB key not set in the Catalog'))
        url=BASE.rstrip('/')+'/'+path.lstrip('/')
        if params:url+='?'+urllib.parse.urlencode(params,doseq=True)
        if url in self._cache:return self._cache[url]
        with self._lock:
            now=time.monotonic()
            if self._cooldown>now:raise RuntimeError(tr(f'SteamGridDB limite les requêtes · réessayer dans ~{int(self._cooldown-now)+1}s', f'SteamGridDB limits requests · try again in ~{int(self._cooldown-now)+1}s'))
            wait=max(0.0,self.MIN_INTERVAL-(now-self._last))
            if wait:time.sleep(wait)
            try:doc,_=fetch_json(url,headers={'Authorization':'Bearer '+key,'User-Agent':'GameDeck/2.2','Accept':'application/json'},timeout=20)
            except urllib.error.HTTPError as ex:
                self._last=time.monotonic()
                if ex.code==429:
                    try:retry=max(10,min(180,int((ex.headers or {}).get('Retry-After') or 30)))
                    except Exception:retry=30
                    self._cooldown=time.monotonic()+retry
                    raise RuntimeError(tr(f'SteamGridDB limite les requêtes · réessayer dans ~{retry}s', f'SteamGridDB limits requests · try again in ~{retry}s')) from ex
                raise
            self._last=time.monotonic()
        if not isinstance(doc,dict) or not doc.get('success',False):
            errs=doc.get('errors') if isinstance(doc,dict) else None;raise RuntimeError('; '.join(map(str,errs or [tr('Réponse SteamGridDB invalide', 'Invalid SteamGridDB answer')])))
        data=doc.get('data')
        if data is None:data=[]
        self._put_cache(url,data);return data
    def probe_key(self,key):
        key=str(key or '').strip()
        if not key or len(key)>512:return {'ok':False,'error':tr('Clé SteamGridDB invalide', 'Invalid SteamGridDB key')}
        try:
            url=BASE+'/search/autocomplete/GameDeck';doc,_=fetch_json(url,headers={'Authorization':'Bearer '+key,'User-Agent':'GameDeck/2.2','Accept':'application/json'},timeout=20)
            if not isinstance(doc,dict) or not doc.get('success',False):
                errs=doc.get('errors') if isinstance(doc,dict) else None;return {'ok':False,'error':'; '.join(map(str,errs or [tr('Réponse SteamGridDB invalide', 'Invalid SteamGridDB answer')]))}
            rows=doc.get('data') or [];return {'ok':True,'results':len(rows) if isinstance(rows,list) else 1}
        except Exception as e:return {'ok':False,'error':redact_text(e)}
    def test(self):
        try:rows=self._get('search/autocomplete/GameDeck');return {'ok':True,'configured':True,'results':len(rows) if isinstance(rows,list) else 1}
        except Exception as e:return {'ok':False,'error':redact_text(e)}
    def search(self,title):
        from .steam_live_names import unmarked
        return self._get('search/autocomplete/'+urllib.parse.quote(unmarked(title),safe=''))
    @staticmethod
    def _steam_image(row):
        url=str(row.get('url') or '') if isinstance(row,dict) else ''
        clean=url.lower().split('?',1)[0]
        return bool(url) and clean.endswith(('.png','.jpg','.jpeg'))
    def _images(self,kind,ident,params=None,id_type='game'):
        q=dict(params or {})
        # Decky's SetCustomArtworkForApp accepts PNG/JPEG only.
        q.setdefault('mimes','png,jpeg')
        rows=self._get(f'{kind}/{id_type}/{int(ident)}',q)
        rows=[x for x in (rows if isinstance(rows,list) else []) if isinstance(x,dict) and self._steam_image(x)]
        def rank(x):
            try:area=int(x.get('width') or 0)*int(x.get('height') or 0)
            except Exception:area=0
            return (int(x.get('score') or 0), x.get('nsfw') is False, area)
        return sorted(rows,key=rank,reverse=True)
    def _artwork(self,id_type,ident,fast=False):
        art={}
        try:
            grids=self._images('grids',ident,{'dimensions':'600x900,660x930,920x430,460x215'},id_type)
            portrait=next((x for x in grids if int(x.get('height') or 0)>int(x.get('width') or 0)),None)
            wide=next((x for x in grids if int(x.get('width') or 0)>int(x.get('height') or 0)),None)
            if portrait:art['cover']=portrait['url']
            if wide:art['header']=wide['url']
        except Exception:pass
        try:
            heroes=self._images('heroes',ident,{},id_type)
            if heroes:art['hero']=heroes[0]['url']
        except Exception:pass
        if not fast:
            try:
                logos=self._images('logos',ident,{},id_type)
                if logos:art['logo']=logos[0]['url']
            except Exception:pass
            try:
                icons=self._images('icons',ident,{},id_type)
                if icons:art['icon']=icons[0]['url']
            except Exception:pass
        return art
    @staticmethod
    def _title_candidates(entry):
        return artwork_search_titles(entry,12)
    def resolve(self,entry,min_score=.78,bulk_fast=False):
        if not isinstance(entry,dict):entry={'title':str(entry or '')}
        # A source may already provide a SteamGridDB game id. Use it directly instead
        # of performing any fuzzy title search. This is especially useful for non-Steam
        # titles whose source manifest already carries a canonical media identity.
        external=entry.get('external_ids') if isinstance(entry.get('external_ids'),dict) else {}
        direct_sgdb=entry.get('sgdb_game_id') or external.get('steamgriddb_game_id') or external.get('sgdb_game_id') or external.get('steamgriddb')
        try:direct_sgdb=int(direct_sgdb or 0)
        except (TypeError,ValueError):direct_sgdb=0
        if direct_sgdb:
            try:
                
                try:art=self._artwork('game',direct_sgdb,bulk_fast)
                except TypeError:art=self._artwork('game',direct_sgdb)
                return {'ok':True,'game_id':direct_sgdb,'name':entry.get('title') or str(direct_sgdb),'score':1.0,
                        'artwork':art,'query_titles':[entry.get('title') or ''],'direct_sgdb':True,'direct_steam':False}
            except Exception as ex:
                if self.logs:self.logs.add('warning','SteamGridDB game id '+str(direct_sgdb)+': '+redact_text(ex))
        # If Steam matching already gave us an AppID, use SGDB's exact Steam-ID endpoints.
        # This eliminates another fuzzy title match and substantially reduces wrong artwork.
        steam_appid=int(entry.get('store_appid') or 0)
        if steam_appid:
            try:
                game=self._get(f'games/steam/{steam_appid}')
                name=(game.get('name') if isinstance(game,dict) else '') or entry.get('title') or str(steam_appid)
                
                try:art=self._artwork('steam',steam_appid,bulk_fast)
                except TypeError:art=self._artwork('steam',steam_appid)
                return {'ok':True,'game_id':game.get('id') if isinstance(game,dict) else None,'steam_appid':steam_appid,
                        'name':name,'score':1.0,'artwork':art,'query_titles':[entry.get('title') or ''],'direct_steam':True}
            except Exception as ex:
                # External-ID association may be absent in SGDB; title search remains a safe fallback.
                if self.logs:self.logs.add('warning','SteamGridDB AppID '+str(steam_appid)+': '+redact_text(ex))
        titles=self._title_candidates(entry)
        if not titles:return {'ok':False,'error':tr('Titre vide', 'Empty title')}
        primary=metadata_search_titles(entry,8) or titles[:1];found={}
        for query in titles[:1 if bulk_fast else 4]:
            for row in self.search(query):
                if not isinstance(row,dict) or not row.get('id') or not row.get('name'):continue
                score=max(_score(t,row['name']) for t in titles);identity_score=max((_score(t,row['name']) for t in primary),default=0.0);gid=int(row['id'])
                if gid not in found or score>found[gid][0]:found[gid]=(score,identity_score,row,query)
            if found and max(v[0] for v in found.values())>=.98:break
        scored=sorted(found.values(),key=lambda x:x[0],reverse=True)
        candidates=[{'id':x[2].get('id'),'name':x[2].get('name'),'score':x[0],'identity_score':x[1],'query':x[3]} for x in scored[:8]]
        if not scored:return {'ok':False,'error':tr('Aucun résultat SteamGridDB', 'No SteamGridDB result'),'query_titles':titles,'candidates':[]}
        score,identity_score,game,best_query=scored[0];base_fallback=identity_score<.94 and score>=min_score
        if score<min_score:return {'ok':False,'needs_review':True,'best':{'id':game['id'],'name':game['name'],'score':score},'query_titles':titles,'match_query':best_query,'base_fallback':base_fallback,'candidates':candidates}
        gid=int(game['id'])
        try:art=self._artwork('game',gid,bulk_fast)
        except TypeError:art=self._artwork('game',gid)
        return {'ok':True,'game_id':gid,'name':game['name'],'score':score,'identity_score':identity_score,'artwork':art,'query_titles':titles,'match_query':best_query,'base_fallback':base_fallback,'candidates':candidates,'direct_steam':False}
