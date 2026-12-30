"""Small persistent cache for GameSourceHub media-service URL resolutions.

Entries live in memory (one file read per session) and are written in batches at
most every SAVE_EVERY seconds plus once at shutdown. A Steam artwork migration asks for
four assets per game over thousands of games: an earlier version re-read and rewrote the whole JSON on
every miss (~1 MiB per game with 2 048 entries, fewer than the catalogue). An unreachable
GameSourceHub opens a short circuit breaker so artwork falls back to the historical URL at
once instead of waiting for a 10 s timeout per asset.
"""
from __future__ import annotations

import hashlib
import threading
import time
from .store import JsonStore
from ..providers.gamesourcehub_media import fetch_media_artwork
from .gsh_media_failure import classify_media_failure
from .runtime_metrics import observed, span

def _fetch_observed(service, gid):
    with span('media.http'):
        return fetch_media_artwork(service, gid)

class GameSourceHubMediaCache:
    # Positive mappings point at content-addressed /api/media/assets/<sha256> URLs.
    # Revalidating them every 6 h created needless GameSourceHub traffic while browsing
    # an already-hydrated library. Keep them fresh for a week and retain them as stale
    # fallback for a month. Negative results are shorter so newly-added media appears.
    TTL=7*24*3600
    NEGATIVE_TTL=60*60
    STALE_TTL=30*24*3600
    MAX_ENTRIES=32768
    SAVE_EVERY=30.0
    DOWN_FOR=300.0

    def __init__(self,path,logs=None):
        self.store=JsonStore(path,{'schema':1,'entries':{}});self.logs=logs
        self.metrics={'hit':0,'miss':0,'network':0,'stale':0,'negative':0,'error':0,'service_down':0,'coalesced':0}
        self._lock=threading.Lock();self._entries=None;self._dirty=False;self._saved_at=time.monotonic();self._down={};self._inflight={}
        self._last_failure_kind="";self._last_failure_code=0;self._last_failure_at=0;self._last_failure_reason="";self._last_failure_hint=""

    @staticmethod
    def _key(service,gid):
        base=str((service or {}).get('base_url') or '')
        return hashlib.sha256((base+'\0'+str(gid or '')).encode('utf-8','ignore')).hexdigest()[:32]

    def _load(self):
        if self._entries is None:
            try:doc=self.store.load() or {}
            except Exception:doc={}
            entries=doc.get('entries') if isinstance(doc,dict) else None
            self._entries={k:v for k,v in (entries or {}).items() if isinstance(v,dict)} if isinstance(entries,dict) else {}
        return self._entries

    def _save_locked(self,force=False):
        if not self._dirty or (not force and time.monotonic()-self._saved_at<self.SAVE_EVERY):return
        entries=self._entries or {}
        if len(entries)>self.MAX_ENTRIES:
            for victim in sorted(entries,key=lambda k:int((entries[k] or {}).get('fetched_at') or 0))[:len(entries)-self.MAX_ENTRIES]:entries.pop(victim,None)
        try:self.store.save({'schema':1,'entries':dict(entries)});self._dirty=False
        except Exception:pass
        self._saved_at=time.monotonic()

    def flush(self):
        with self._lock:self._save_locked(force=True)

    def _stale(self,cached,now):
        if cached and now-int(cached.get('fetched_at') or 0)<self.STALE_TTL and cached.get('artwork'):
            self.metrics['stale']+=1;return {'artwork':dict(cached.get('artwork') or {}),**({'artwork_meta':dict(cached['artwork_meta'])} if cached.get('artwork_meta') else {}),'state':'stale'}
        return None

    @observed('media.resolve')
    def resolve(self,service,gid,force=False):
        gid=str(gid or '').strip();key=self._key(service,gid);now=int(time.time())
        if not gid or not key:return {'artwork':{},'state':'unavailable'}
        base=str((service or {}).get('base_url') or '');waiter=None;leader=False
        with self._lock:
            cached=self._load().get(key)
            if cached and not force and now<int(cached.get('expires_at') or 0) and (not cached.get('artwork') or cached.get('roles_version')==1):
                art=dict(cached.get('artwork') or {});self.metrics['hit' if art else 'negative']+=1
                return {'artwork':art,**({'artwork_meta':dict(cached['artwork_meta'])} if cached.get('artwork_meta') else {}),'state':'hit' if art else 'negative'}
            if time.monotonic()<self._down.get(base,0.0):
                self.metrics['service_down']+=1
                return self._stale(cached,now) or {'artwork':{},'state':'service-down'}
            waiter=self._inflight.get(key)
            if waiter is None:
                waiter=threading.Event();self._inflight[key]=waiter;leader=True;self.metrics['miss']+=1
            else:self.metrics['coalesced']+=1
        if not leader:
            # A cover/detail/background worker may ask for the same game at once. Let
            # one request populate the persistent cache instead of stampeding GSH.
            waiter.wait(12.0)
            with self._lock:
                row=self._load().get(key)
                if row:
                    art=dict(row.get('artwork') or {});self.metrics['hit' if art else 'negative']+=1
                    return {'artwork':art,**({'artwork_meta':dict(row['artwork_meta'])} if row.get('artwork_meta') else {}),'state':'coalesced-hit' if art else 'negative'}
                return self._stale(cached,int(time.time())) or {'artwork':{},'state':'coalesced-timeout'}
        try:
            try:art=_fetch_observed(service,gid)
            except Exception as exc:
                # Only exception type and numeric HTTP code go into support bundles.
                # Never expose a signed URL, token, or full exception string.
                reason, code, hint = classify_media_failure(exc)
                with self._lock:
                    self._last_failure_kind=type(exc).__name__;self._last_failure_code=code;self._last_failure_at=int(time.time())
                    self._last_failure_reason=reason;self._last_failure_hint=hint
                    self.metrics['error']+=1;first=time.monotonic()>=self._down.get(base,0.0)
                    self._down[base]=time.monotonic()+self.DOWN_FOR
                    result=self._stale(cached,now) or {'artwork':{},'state':'error'}
                if first and self.logs:
                    try:self.logs.add('warning',f'[gsh-media] service injoignable ({reason}{f" HTTP {code}" if code else ""}), URLs historiques utilisées pendant {int(self.DOWN_FOR)} s')
                    except Exception:pass
                return result
            with self._lock:
                self.metrics['network']+=1;self._down.pop(base,None)
                self._load()[key]={'gid':gid,'base_url':base,'artwork':dict(art),'artwork_meta':getattr(art,'metadata',{}),'roles_version':1,'fetched_at':now,'expires_at':now+(self.TTL if art else self.NEGATIVE_TTL)}
                self._dirty=True;self._save_locked()
            return {'artwork':dict(art),**({'artwork_meta':art.metadata} if getattr(art,'metadata',{}) else {}),'state':'network' if art else 'negative'}
        finally:
            with self._lock:
                done=self._inflight.pop(key,None)
                if done:done.set()

    def status(self):
        with self._lock:return {'ok':True,**self.metrics,'entries':len(self._entries or {}),'services_down':sum(1 for v in self._down.values() if v>time.monotonic()),'positive_ttl_s':self.TTL,'negative_ttl_s':self.NEGATIVE_TTL,'max_entries':self.MAX_ENTRIES,'last_failure_kind':self._last_failure_kind,'last_failure_code':self._last_failure_code,'last_failure_at':self._last_failure_at,'last_failure_reason':self._last_failure_reason,'last_failure_hint':self._last_failure_hint}
