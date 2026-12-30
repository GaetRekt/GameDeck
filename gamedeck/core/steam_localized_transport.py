"""Paced, cancellable read-only Store requests with bounded gate waits and HTTPS timeouts."""
import threading
import time
import urllib.error
import urllib.parse
from .secure_fetch import fetch_json
from .runtime_metrics import count, span
from .steam_store_items import country, items_url

class LocalWait(Exception):
    """GameDeck's own wait (the gate busy, the pause after a 429, the time given, a stop): not an answer of Steam."""
class LocalTimeout(LocalWait,TimeoutError):pass
class LocalStop(LocalWait,InterruptedError):pass


class SteamLocalizedTransport:
    def __init__(self):
        self._gate=threading.Lock();self._last=0.0;self._retry=0.0
    def fetch(self,aid,language,stop=None,cc='',items=False):
        """Steam's page of the app (appdetails) in ``language`` for the store of ``cc``; with ``items``, also GetItems (the
        players' reviews, a promotion's end, the release days, the logo: steam_store_items), kept under ``_items``."""
        reply=self._one(aid,language,stop,'https://store.steampowered.com/api/appdetails?'+urllib.parse.urlencode({'appids':aid,'l':language,'cc':country(cc)}),2*1024*1024)
        if items and isinstance(reply,dict) and not (stop is not None and stop.is_set()):
            reply={**reply,'_items':self.items(aid,language,stop,cc)}
        return reply
    def items(self,aid,language,stop=None,cc=''):
        """GetItems alone, None when it could not be read: the page's facts stand without them."""
        try:return self._one(aid,language,stop,items_url(aid,language,cc),512*1024)
        except Exception:count('metadata.localized.error');return None
    def _one(self,aid,language,stop,url,most):
        deadline=time.monotonic()+4
        stopped=lambda:bool(stop is not None and stop.is_set())
        while not self._gate.acquire(timeout=.1):
            if stopped() or time.monotonic()>=deadline:raise LocalTimeout('Steam metadata busy')
        try:
            if stopped():raise LocalStop('Backend stopping')
            now=time.monotonic()
            if now<self._retry:raise LocalTimeout('Steam metadata cooldown')
            delay=max(0,1-(now-self._last))
            while delay>0:
                if stopped() or time.monotonic()>=deadline:raise LocalStop('Steam metadata interrupted')
                pause=min(.1,delay)
                if stop is not None:stop.wait(pause)
                else:time.sleep(pause)
                delay=max(0,1-(time.monotonic()-self._last))
            remaining=min(3.0,deadline-time.monotonic())
            if remaining<=0:raise LocalTimeout('Steam metadata deadline')
            count('metadata.localized.http')
            try:
                with span('metadata.localized.fetch'):
                    reply,_=fetch_json(url,headers={'User-Agent':'GameDeck/2.2','Accept':'application/json'},timeout=remaining,max_bytes=most)
                return reply
            except urllib.error.HTTPError as error:
                if error.code==429:self._retry=time.monotonic()+60
                raise
            finally:self._last=time.monotonic()
        finally:self._gate.release()
