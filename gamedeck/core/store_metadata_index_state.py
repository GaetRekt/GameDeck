import json
import time
from pathlib import Path
from .atomic_io import atomic_read_text, atomic_write_chunks, json_chunks
from .release_metadata import match_title_variant, normalize_match_name
from .title_scripts import foreign_key
from .redaction import redact_text


class StoreAppIndexStateMixin:
    def _app_list_path(self):
        try:return Path(self.catalog.store.path).parent/'steam-applist-cache.json'
        except Exception:return Path.home()/'.local/share/gamedeck/steam-applist-cache.json'

    @staticmethod
    def _atomic_json(path,data):
        path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
        atomic_write_chunks(path,json_chunks(data,ensure_ascii=False,separators=(',',':')),0o600)

    @staticmethod
    def _app_rows(doc):
        if not isinstance(doc,dict):return []
        if isinstance(doc.get('apps'),list):return doc.get('apps') or []
        node=doc.get('applist')
        if isinstance(node,dict) and isinstance(node.get('apps'),list):return node.get('apps') or []
        return []

    @classmethod
    def _build_app_index(cls,rows):
        exact={};variant={};count=0
        def add(bucket,key,row):
            if not key:return
            xs=bucket.setdefault(key,[]);aid=int(row['appid'])
            if not any(int(x[0])==aid for x in xs):xs.append((aid,str(row['name'])))
        for raw in rows or []:
            if not isinstance(raw,dict):continue
            try:aid=int(raw.get('appid') or raw.get('app_id') or 0)
            except (TypeError,ValueError):continue
            name=str(raw.get('name') or raw.get('app_name') or '').strip()
            if aid<=0 or not name:continue
            row={'appid':aid,'name':name};count+=1
            # A name with no Latin word is filed under its own letters, not under nothing or its digits alone.
            key=normalize_match_name(name);other=normalize_match_name(match_title_variant(name))
            add(exact,foreign_key(name,key) or key,row);add(variant,foreign_key(name,other) or other,row)
        return {'exact':exact,'variant':variant,'apps':count}

    def _app_list_unavailable_path(self):
        return self._app_list_path().with_name('steam-applist-unavailable.json')

    @classmethod
    def _app_list_failure_policy(cls,exc):
        code=getattr(exc,'code',None);text=str(exc or '').casefold()
        permanent=code in {400,401,403,404,405,410} or (('method' in text and 'not found' in text) or any(x in text for x in (
            'no longer scale','deprecated','obsolète','response vide','réponse vide')))
        return ('permanent',cls.APP_LIST_PERMANENT_RETRY_AFTER) if permanent else ('transient',cls.APP_LIST_TRANSIENT_RETRY_AFTER)

    def _remember_app_list_failure(self,exc,kind=None,retry_after=None):
        if kind is None or retry_after is None:kind,retry_after=self._app_list_failure_policy(exc)
        now=time.time();self._app_index_failed_at=now;self._app_index_retry_at=now+int(retry_after)
        self._app_index_failure_kind=str(kind);self._app_index_failure_error=redact_text(exc)[:300]
        payload={'failed_at':int(now),'kind':self._app_index_failure_kind,'retry_after':int(retry_after),'error':self._app_index_failure_error}
        try:self._atomic_json(self._app_list_unavailable_path(),payload)
        except Exception:pass
        return payload

    def reset_app_index(self):
        with self._app_index_lock:
            self._clear_app_list_failure();self._app_index=None
            self._app_index_info={'available':False,'source':'none','apps':0,'keys':0,'error':''}
            try:self._app_list_path().unlink(missing_ok=True)
            except OSError:pass

    def seed_runtime_app_index(self,rows):
        clean=[];seen=set()
        for raw in (rows or [])[:30000] if isinstance(rows,list) else []:
            if not isinstance(raw,dict):continue
            try:aid=int(raw.get('appid') or raw.get('app_id') or 0)
            except (TypeError,ValueError):continue
            name=str(raw.get('name') or '').strip()
            if aid<=0 or aid>=0x80000000 or not name or aid in seen:continue
            seen.add(aid);clean.append({'appid':aid,'name':name[:300]})
        with self._app_index_lock:
            self._runtime_app_rows=clean;self._app_index=None
            self._app_index_info={'available':False,'source':'runtime-seed','apps':len(clean),'keys':0,'error':''}
        return {'ok':True,'apps':len(clean)}

    def _clear_app_list_failure(self):
        self._app_index_failed_at=0.0;self._app_index_retry_at=0.0
        self._app_index_failure_kind='';self._app_index_failure_error=''
        try:self._app_list_unavailable_path().unlink(missing_ok=True)
        except OSError:pass

    def _recent_app_list_failure(self):
        now=time.time()
        if self._app_index_retry_at>now:
            return {'age':max(0.0,now-self._app_index_failed_at),'remaining':max(1,int(self._app_index_retry_at-now)),
                    'kind':self._app_index_failure_kind or 'memory','error':self._app_index_failure_error}
        marker={}
        try:
            m=self._app_list_unavailable_path()
            if m.is_file():marker=json.loads(atomic_read_text(m,encoding='utf-8',max_bytes=64*1024)) or {}
        except Exception:marker={}
        failed_at=float(marker.get('failed_at') or 0)
        if not failed_at:return None
        retry_after=int(marker.get('retry_after') or 24*3600);age=max(0.0,now-failed_at)
        if age>=retry_after:return None
        self._app_index_failed_at=failed_at;self._app_index_retry_at=failed_at+retry_after
        self._app_index_failure_kind=str(marker.get('kind') or 'legacy');self._app_index_failure_error=redact_text(marker.get('error') or '')
        if marker.get('error') != self._app_index_failure_error:
            clean=dict(marker);clean['error']=self._app_index_failure_error
            try:self._atomic_json(self._app_list_unavailable_path(),clean)
            except Exception:pass
        return {'age':age,'remaining':max(1,int(retry_after-age)),'kind':self._app_index_failure_kind,'error':self._app_index_failure_error}

    def _known_catalog_rows(self):
        if self.catalog is None:return []
        def known(g):
            try:aid=int(g.get('store_appid') or 0)
            except Exception:aid=0
            meta=g.get('enrichment') or {}
            name=str(meta.get('name') or (g.get('title') if g.get('title_origin')=='steam' else '') or '').strip()
            return {'appid':aid,'name':name} if aid>0 and name else None
        try:
            picked=getattr(self.catalog,'picked',None)
            if callable(picked):return picked(known,False)
            return [row for row in map(known,self.catalog.list(False) or []) if row]
        except Exception:return []
