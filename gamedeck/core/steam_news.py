"""Bounded localized announcements; the legacy GetNewsForApp feed mixed press languages."""
import html
import json
import re
import threading
import time
from .secure_fetch import fetch_json
from .redaction import redact_text
from .runtime_metrics import count as metric_count
from .i18n import tr

class SteamNewsService:
    TTL=15*60
    MAX_CACHE=256
    MAX_BYTES=8*1024*1024
    def __init__(self,logs=None):
        self.logs=logs;self._cache={};self._cache_bytes=0;self._lock=threading.Lock()
    @staticmethod
    def _clean(value,limit=700):
        text=str(value or '')[:200000]
        text=re.sub(r'(?is)<(script|style)\b[^<>]*>.*?(?:</\1\s*>|$)',' ',text)
        text=re.sub(r'(?is)\[(img|previewyoutube|video)(?:=[^\]]*)?\].*?\[/\1\]',' ',text)
        text=re.sub(r'<[^<>]*>',' ',text)
        text=re.sub(r'\[[^\[\]]*\]',' ',text)
        return re.sub(r'\s+',' ',html.unescape(text)).strip()[:limit]
    def get(self,app_id,count=4,maxlength=700,language='english'):
        try:aid=0 if isinstance(app_id,bool) else int(app_id or 0)
        except (TypeError,ValueError,OverflowError):aid=0
        if aid<=0 or aid>=0x80000000:return {'ok':False,'items':[],'error':tr('Ce jeu n’a pas de page Steam connue', 'This game has no known Steam page')}
        try:number=max(1,min(10,int(count or 4)));maxlength=max(160,min(1800,int(maxlength or 700)))
        except (TypeError,ValueError,OverflowError):number=4;maxlength=700
        # Optional presentation code must never be imported while bootstrapping Decky RPCs.
        try:
            from .steam_news_events import news_language,localized_events
            language=news_language(language);key=(aid,number,maxlength,language)
            def cached():
                hit=self._cache.get(key)
                if hit and time.monotonic()-hit[0]<(self.TTL if hit[1].get('ok') else 30):
                    return hit[1]
                return None
            hit=cached()
            if hit is not None:
                metric_count('steam_news.cache_hit')
                return hit
            if not self._lock.acquire(timeout=4):return {'ok':False,'app_id':aid,'items':[],'error':tr('Actualités Steam occupées, réessayer dans un instant.', 'Steam news busy, try again in a moment.')}
            try:
                hit=cached()
                if hit is not None:
                    metric_count('steam_news.coalesced');return hit
                try:result=localized_events(aid,number,maxlength,language,fetch_json,self._clean)
                except Exception as error:result={'ok':False,'app_id':aid,'items':[],'error':redact_text(error)}
                size=len(json.dumps(result,ensure_ascii=False).encode('utf-8','backslashreplace'))
                previous=self._cache.pop(key,None)
                if previous:self._cache_bytes-=previous[2]
                self._cache[key]=(time.monotonic(),result,size);self._cache_bytes+=size
                metric_count('steam_news.cache_insert_bytes',size)
                while len(self._cache)>self.MAX_CACHE or self._cache_bytes>self.MAX_BYTES:
                    self._cache_bytes-=self._cache.pop(next(iter(self._cache)))[2];metric_count('steam_news.cache_eviction')
                return result
            finally:self._lock.release()
        except Exception as error:
            if self.logs:self.logs.add('warning','Steam news: '+redact_text(error))
            return {'ok':False,'app_id':aid,'items':[],'error':redact_text(error)}
