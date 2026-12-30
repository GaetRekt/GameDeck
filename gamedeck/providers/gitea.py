import asyncio, json, time
from urllib.parse import urlparse, quote
from .base import Provider
from ..core.secure_fetch import fetch_json

INSTALLABLE=('.appimage','.run','.sh','.exe')

class GiteaReleaseProvider(Provider):
    def __init__(self,cfg):
        self.id=cfg['id']; self.name=cfg.get('name',self.id); self.url=cfg['url'].rstrip('/')
        self.enabled=cfg.get('enabled',True); self._items={}; self._fetched=0
        u=urlparse(self.url); parts=[p for p in u.path.split('/') if p]
        if u.scheme!='https' or len(parts)<2: raise ValueError('Gitea repository URL must be HTTPS and include owner/repo')
        self.base=f'{u.scheme}://{u.netloc}'; self.owner,self.repo=parts[0],parts[1]
    def describe(self):
        return {'id':self.id,'name':self.name,'enabled':self.enabled,'url':self.url,'type':'gitea'}
    @staticmethod
    def normalize_releases(doc, provider_id, title):
        out={}
        if not isinstance(doc,list): return out
        for rel in doc[:30]:
            tag=str(rel.get('tag_name') or rel.get('name') or 'release')
            for a in rel.get('assets') or []:
                name=str(a.get('name') or '')
                dl=a.get('browser_download_url')
                if not name.lower().endswith(INSTALLABLE) or not isinstance(dl,str) or not dl.startswith('https://'):continue
                aid=str(a.get('id') or name)
                gid=f'{tag}:{aid}'
                runner='wine' if name.lower().endswith('.exe') else 'native'
                out[gid]={'provider':provider_id,'id':gid,'title':title,'version':tag,'asset':name,
                          'kind':'http','url':dl,'filename':name,'runner':runner,'executable':True,
                          'description':rel.get('body') or ''}
        return out
    async def refresh(self):
        api=f'{self.base}/api/v1/repos/{quote(self.owner)}/{quote(self.repo)}/releases'
        def fetch():
            doc,_=fetch_json(api,headers={'User-Agent':'GameDeck/2.2','Accept':'application/json'},timeout=15)
            return doc
        doc=await asyncio.to_thread(fetch)
        self._items=self.normalize_releases(doc,self.id,self.name);self._fetched=time.time()
    def _stale(self):return not self._items or time.time()-self._fetched>600
    async def search(self,q):
        if self._stale():
            try:await self.refresh()
            except Exception:
                if not self._items:return []
        q=(q or '').lower().strip(); out=[]
        for x in self._items.values():
            hay=f"{x['title']} {x.get('version','')} {x.get('asset','')}".lower()
            if not q or q in hay:
                out.append({k:x.get(k) for k in ('provider','id','title','version','asset','runner','description')})
        return out
    async def resolve(self,gid):
        if not self._items:await self.refresh()
        x=self._items.get(gid)
        return dict(x) if x else None
