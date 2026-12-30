"""Small language-specific presentation cache; no catalogue writes or background worker."""
from collections import OrderedDict
import json
import threading
import time
from .steam_localized_projection import steam_language, project
from .steam_localized_transport import LocalWait, SteamLocalizedTransport
from .steam_store_items import country
from .runtime_metrics import count

_INIT=threading.Lock()
class SteamLocalizedMetadata:
    MAX_ENTRIES=128
    MAX_BYTES=8*1024*1024
    ITEMS_WITHIN=6.0   # seconds: past them the sheet is answered without GetItems' facts
    def __init__(self):
        self.transport=SteamLocalizedTransport();self._lock=threading.Lock();self._cache=OrderedDict();self._pending={};self._bytes=0;self._english_pages=OrderedDict()
    def get(self,aid,language,stop=None,cc=''):
        try:aid=0 if isinstance(aid,bool) or isinstance(aid,float) and not aid.is_integer() else int(aid)
        except (TypeError,ValueError,OverflowError):aid=0
        language=steam_language(language);none={'ok':False,'app_id':aid,'language':language,'presentation':{}}
        cc=country(cc)
        if aid<=0 or aid>=0x80000000 or stop is not None and stop.is_set():return none
        key=(aid,language) if cc=='FR' else (aid,language,cc);owner=False
        with self._lock:
            hit=self._cache.get(key)
            if hit and time.monotonic()-hit[0]<(6*3600 if hit[1].get('ok') else 30):
                self._cache.move_to_end(key);count('metadata.localized.cache_hit');return hit[1]
            event=self._pending.get(key)
            if event is None:
                if len(self._pending)>=16:return none
                event=threading.Event();self._pending[key]=event;owner=True
        if not owner:
            count('metadata.localized.coalesced')
            until=time.monotonic()+9
            while not event.wait(.1):
                if stop is not None and stop.is_set() or time.monotonic()>=until:return none
            with self._lock:return self._cache.get(key,(0,none))[1]
        value,keep,started=none,True,time.monotonic()
        try:
            count('metadata.localized.miss')
            # The page in the console's language, then the English one (kept 6 h: it only says whether Steam gave its
            # English text), then GetItems (reviews, a promotion's end, the release days, the logo) if time is left:
            # GetItems before the English page put a French sheet past the interface's ten seconds.
            page=self.transport.fetch(aid,language,stop,cc=cc)
            ok=bool(project(page,aid,language)) and not (stop is not None and stop.is_set())
            english=self._english(aid,stop) if ok and language!='english' else None
            if ok and isinstance(page,dict) and not (stop is not None and stop.is_set()) and time.monotonic()-started<self.ITEMS_WITHIN:
                page={**page,'_items':self.transport.items(aid,language,stop,cc)}
            value=project(page,aid,language) or none
            if value.get('ok') and english:self._compare(value,english)
        except LocalWait:value,keep={**none,'retryable':True},False   # GameDeck's own wait, not Steam's answer: asked again next time
        except Exception:count('metadata.localized.error')
        finally:
            size=len(json.dumps(value,ensure_ascii=False).encode('utf-8','backslashreplace'))
            with self._lock:
                previous=self._cache.pop(key,None)
                if previous:self._bytes-=previous[2]
                if keep and size<=self.MAX_BYTES:self._cache[key]=(time.monotonic(),value,size);self._bytes+=size
                while self._cache and (len(self._cache)>self.MAX_ENTRIES or self._bytes>self.MAX_BYTES):
                    _,old=self._cache.popitem(last=False);self._bytes-=old[2]
                self._pending.pop(key,None);event.set()
        return value
    def _english(self,aid,stop):
        """The English page's presentation, kept 6 h when Steam gave one."""
        with self._lock:
            hit=self._english_pages.get(aid)
            if hit and time.monotonic()-hit[0]<6*3600:return hit[1]
        try:english=project(self.transport.fetch(aid,'english',stop),aid,'english')
        except LocalWait:raise   # never answered without the comparison: asked again
        except Exception:return None
        if english:
            with self._lock:
                self._english_pages[aid]=(time.monotonic(),english)
                while len(self._english_pages)>self.MAX_ENTRIES:self._english_pages.popitem(last=False)
        return english
    @staticmethod
    def _compare(value,english):
        norm=lambda text:' '.join(str(text).split()).casefold()
        mine,theirs=value['presentation'],(english or {}).get('presentation') or {}
        if mine.get('description') and theirs.get('description'):value['description_matches_english']=norm(mine['description'])==norm(theirs['description'])
        # Steam gives its English short text when a game has none in the language asked: never shown as French
        if mine.get('short_description') and theirs.get('short_description'):value['short_matches_english']=norm(mine['short_description'])==norm(theirs['short_description'])

def localized_game_presentation(app,aid,language,cc=''):
    if app is None:return {'ok':False,'app_id':aid,'language':steam_language(language),'presentation':{}}
    if getattr(app,'settings',None) is not None and app.settings.get().get('catalog_store_enrichment') is False:return {'ok':False,'disabled':True,'app_id':aid,'language':steam_language(language),'presentation':{}}
    metadata=app.store_metadata
    with _INIT:
        service=getattr(metadata,'_localized_sheet_service',None)
        if service is None:service=SteamLocalizedMetadata();metadata._localized_sheet_service=service
    return service.get(aid,language,getattr(app,'_maintenance_stop',None),cc)
