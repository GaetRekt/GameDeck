import hashlib
import json
import time
from .external_metadata_shared import CACHE_TTL, EMPTY_TTL, _cache_title
from .redaction import redact_text


class ExternalMetadataStateMixin:
    def _cfg(self):
        try:return self.settings.get() if self.settings else {}
        except Exception:return {}

    def enabled(self): return self._cfg().get('external_metadata', True) is not False

    def igdb_configured(self):
        c=self._cfg();return bool(str(c.get('igdb_client_id') or '').strip() and str(c.get('igdb_client_secret') or '').strip())

    def mode(self):
        if not self.enabled():return 'off'
        return 'igdb+pcgw' if self.igdb_configured() else 'pcgw'

    def scan_mode(self):
        """Cache identity for bulk matching. Changing either Twitch credential retries old misses."""
        if not self.enabled():return 'off'
        if not self.igdb_configured():return 'pcgw'
        c=self._cfg();raw=(str(c.get('igdb_client_id') or '')+'\0'+str(c.get('igdb_client_secret') or '')).encode('utf-8','replace')
        return 'igdb+pcgw:'+hashlib.sha256(raw).hexdigest()[:10]

    def status(self):
        return {'enabled':self.enabled(),'igdb':self.igdb_configured(),'pcgamingwiki':self.enabled(),'mode':self.mode(),
                'scan_mode':self.scan_mode(),'provider_backoff':{k:max(0,int(v-time.monotonic())) for k,v in self._down_until.items()}}

    def _load(self):
        if self._cache is None:
            try:
                doc=json.loads(atomic_read_text(self.cache_path,encoding='utf-8',max_bytes=32*1024*1024))
                self._cache=doc.get('entries',{}) if isinstance(doc,dict) and doc.get('schema')==1 else {}
            except (OSError,ValueError):self._cache={}
        return self._cache

    def save(self):
        with self._lock:
            if not self._dirty or self._cache is None:return False
            if len(self._cache)>50000:self._cache=dict(sorted(self._cache.items(),key=lambda kv:kv[1].get('t',0))[-50000:])
            generation=self._generation;snapshot={'schema':1,'entries':dict(self._cache)}
        try:
            self.cache_path.parent.mkdir(parents=True,exist_ok=True)
            from . import external_metadata as public
            public.atomic_write_chunks(self.cache_path,json_chunks(snapshot,ensure_ascii=False,separators=(',',':')),0o600)
            with self._lock:
                if self._generation==generation:self._dirty=False
            return True
        except OSError as e:
            with self._lock:self._dirty=True
            if self.logs:self.logs.add('warning',f'cache métadonnées externes non enregistré : {redact_text(e)}')
            return False

    def _cached(self,service,title):
        key=f'{service}\x1f{_cache_title(title)}';hit=self._load().get(key)
        if isinstance(hit,dict):
            age=time.time()-float(hit.get('t') or 0)
            if age<(CACHE_TTL if hit.get('r') else EMPTY_TTL):return True,hit.get('r')
        return False,None

    def _remember(self,service,title,result):
        key=f'{service}\x1f{_cache_title(title)}'
        with self._lock:
            self._load()[key]={'t':int(time.time()),'r':result};self._dirty=True;self._generation+=1

    def _pace(self,service,interval):
        with self._lock:
            now=time.monotonic();slot=max(now,self._last[service]);self._last[service]=slot+interval;wait=slot-now
        if wait>0:time.sleep(wait)

    def _provider_allowed(self,service,force=False): return bool(force or time.monotonic()>=float(self._down_until.get(service) or 0))

    def _provider_failed(self,service):
        with self._lock:
            n=int(self._fail_streak.get(service) or 0)+1;self._fail_streak[service]=n
            if n>=2:self._down_until[service]=time.monotonic()+600

    def _provider_ok(self,service):
        with self._lock:self._fail_streak[service]=0;self._down_until[service]=0.0

    def reset_provider(self,service):
        if service not in self._fail_streak:return
        with self._lock:self._fail_streak[service]=0;self._down_until[service]=0.0
        if service=='igdb':self._token=None
from .atomic_io import atomic_read_text, json_chunks
