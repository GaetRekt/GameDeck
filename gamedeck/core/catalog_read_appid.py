from .catalog_common import _jcopy
from .catalog_sqlite import MISS


class CatalogReadAppIdMixin:
    @staticmethod
    def _appid_variants(value):
        try:raw=int(value)
        except (TypeError,ValueError):return ()
        u=raw & 0xffffffff;s=u-0x100000000 if u>0x7fffffff else u;out=[]
        for x in (raw,u,s):
            if x not in out:out.append(x)
        return tuple(out)

    @staticmethod
    def _appid_row_rank(x):
        return (1 if x.get('installed') else 0,1 if x.get('adopted_shortcut') else 0,0 if x.get('stale') else 1,0 if x.get('identity_unreliable') else 1,len(x.get('sources') or []),int(x.get('updated_at') or 0))

    def by_appid(self,app_id):
        variants=self._appid_variants(app_id)
        if not variants:return None
        hit=self.index_by_appid(variants)                    # SQLite index first
        if hit is not MISS:return self._project_catalog_artwork(hit)
        c=self._read_cache();idx=c.get('by_appid')
        if idx is None:
            buckets={}
            for x in c['rows']:
                try:aid=int(x.get('steam_appid') or 0)
                except (TypeError,ValueError):aid=0
                if not aid:continue
                for key in self._appid_variants(aid):buckets.setdefault(key,[]).append(x)
            idx={key:max(rows,key=self._appid_row_rank) for key,rows in buckets.items()};c['by_appid']=idx
        row=next((idx.get(key) for key in variants if idx.get(key) is not None),None)
        return _jcopy(row) if row is not None else None
