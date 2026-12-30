"""Rate-limited Steam Store transport and persistent search cache."""
import json
import time
import urllib.error
import urllib.parse

from .secure_fetch import fetch_json as _secure_fetch_json
from .atomic_io import atomic_read_text


def _fetch_json(*args,**kwargs):
    from . import store_metadata as public
    return getattr(public,'fetch_json',_secure_fetch_json)(*args,**kwargs)
from .store_metadata_shared import StoreRateLimited


class StoreTransportMixin:
    def _slot(self):
        now=time.monotonic()
        if self._cooldown_until>now:
            raise StoreRateLimited(round(self._cooldown_until-now))
        wait=max(0.0,getattr(self,'_interval',self.MIN_INTERVAL)-(now-self._last_request))
        if wait:time.sleep(wait)

    @classmethod
    def _retry_after(cls,exc):
        try:raw=(exc.headers or {}).get('Retry-After')
        except Exception:raw=None
        try:return min(cls.MAX_RETRY_AFTER,max(10,int(raw)))
        except Exception:return 45

    def _request(self,url):
        with self._request_lock:
            self._slot()
            try:
                doc,_=_fetch_json(url,headers={'User-Agent':'GameDeck/2.2','Accept':'application/json'},timeout=20)
                self._last_request=time.monotonic()
                self._clean_streak=getattr(self,'_clean_streak',0)+1
                if self._clean_streak>=20:
                    self._interval=max(self.FLOOR_INTERVAL,getattr(self,'_interval',self.MIN_INTERVAL)*0.85);self._clean_streak=0
                return doc
            except urllib.error.HTTPError as ex:
                self._last_request=time.monotonic()
                if ex.code==429:
                    self._interval=min(self.CEIL_INTERVAL,max(self.MIN_INTERVAL,getattr(self,'_interval',self.MIN_INTERVAL)*2));self._clean_streak=0
                    retry=self._retry_after(ex);self._cooldown_until=time.monotonic()+retry
                    now=time.monotonic()
                    if now-self._last_429_log>max(20,retry/2):
                        self.logs.add('warning',f'Steam Store rate-limit 429 · pause {retry}s')
                        self._last_429_log=now
                    raise StoreRateLimited(retry) from ex
                raise

    @staticmethod
    def cdn_artwork(app_id):
        aid=int(app_id)
        base=f'https://steamcdn-a.akamaihd.net/steam/apps/{aid}'
        # Keep the established high-resolution URL in persisted catalogue data.
        # ArtworkManager transparently tries the non-2x sibling for legacy titles
        # when this asset does not exist.
        return {'cover':f'{base}/library_600x900_2x.jpg','hero':f'{base}/library_hero.jpg','logo':f'{base}/logo.png','header':f'{base}/header.jpg'}

    def _fetch(self,app_id,language='french',country='FR'):
        key=(int(app_id),language,country)
        if key in self._details_cache:return self._details_cache[key]
        q=urllib.parse.urlencode({'appids':int(app_id),'l':language,'cc':country})
        doc=self._request('https://store.steampowered.com/api/appdetails?'+q)
        if len(self._details_cache)>=self.MAX_CACHE:self._details_cache.clear()
        self._details_cache[key]=doc
        return doc

    def _search_cache_path(self):
        return self._app_list_path().with_name('steam-search-cache.json')

    def _load_disk_search(self):
        if self._disk_search is not None:return self._disk_search
        with self._disk_lock:
            if self._disk_search is None:
                try:
                    doc=json.loads(atomic_read_text(self._search_cache_path(),encoding='utf-8',max_bytes=64*1024*1024))
                    rows=doc.get('entries') if isinstance(doc,dict) and doc.get('schema')==1 else {}
                    self._disk_search=rows if isinstance(rows,dict) else {}
                except (OSError,ValueError):
                    self._disk_search={}
        return self._disk_search

    def save_search_cache(self):
        """Persist new storesearch answers (called by the bulk matcher at each flush)."""
        if not self._disk_dirty or self._disk_search is None:return False
        with self._disk_lock:
            entries=self._disk_search
            if len(entries)>self.SEARCH_CACHE_MAX:
                keep=sorted(entries.items(),key=lambda kv:kv[1].get('t',0),reverse=True)[:self.SEARCH_CACHE_MAX]
                entries=self._disk_search=dict(keep)
            snapshot={'schema':1,'entries':dict(entries)};self._disk_dirty=False
        try:self._atomic_json(self._search_cache_path(),snapshot);return True
        except Exception as ex:
            self.logs.add('warning',f'cache recherche Steam non enregistré : {ex}');return False

    def _search(self,query,language='english',country='US'):
        key=(query.casefold().strip(),language,country)
        if key in self._search_cache:return self._search_cache[key]
        dkey='\x1f'.join(key);disk=self._load_disk_search();hit=disk.get(dkey)
        if isinstance(hit,dict):
            age=time.time()-float(hit.get('t') or 0)
            rows=hit.get('r') if isinstance(hit.get('r'),list) else None
            if rows is not None and age<(self.SEARCH_CACHE_TTL if rows else self.SEARCH_CACHE_EMPTY_TTL):
                if len(self._search_cache)>=self.MAX_CACHE:self._search_cache.clear()
                self._search_cache[key]=rows;return rows
        q=urllib.parse.urlencode({'term':query,'l':language,'cc':country})
        doc=self._request('https://store.steampowered.com/api/storesearch/?'+q)
        rows=doc.get('items') or [] if isinstance(doc,dict) else []
        rows=[x for x in rows if isinstance(x,dict) and x.get('id') and x.get('name') and x.get('type','app')=='app']   # a package or a bundle has a number that is not a game's
        compact=[{'id':int(x['id']),'name':str(x.get('name')),'tiny_image':str(x.get('tiny_image') or '')} for x in rows[:20]]
        if len(self._search_cache)>=self.MAX_CACHE:self._search_cache.clear()
        self._search_cache[key]=compact
        with self._disk_lock:
            disk[dkey]={'t':int(time.time()),'r':compact};self._disk_dirty=True
        return compact
