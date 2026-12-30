import asyncio
import html
import re
import shutil
import subprocess
import time
from urllib.parse import quote

from .base import Provider
from ..core.secure_fetch import fetch_json, fetch_json_request
from ..core.i18n import tr

API='https://flathub.org/api/v2'
APPID_RE=re.compile(r'[A-Za-z][A-Za-z0-9_-]*(\.[A-Za-z0-9_-]+){2,}')


def _plain(value):
    s=re.sub(r'<[^>]+>',' ',str(value or ''))
    return ' '.join(html.unescape(s).split())


def _rows(doc):
    if isinstance(doc,list):return doc
    if not isinstance(doc,dict):return []
    for key in ('hits','results','apps','data','items'):
        v=doc.get(key)
        if isinstance(v,list):return v
        if isinstance(v,dict):
            for k in ('hits','results','items'):
                if isinstance(v.get(k),list):return v[k]
    return []


class FlathubProvider(Provider):
    def __init__(self,cfg,user_context=None):
        self.id=cfg['id'];self.name=cfg.get('name',self.id);self.enabled=cfg.get('enabled',True)
        self.remote=str(cfg.get('remote') or 'flathub');self._cache={};self._fetched={};self.user=user_context
        # Same rule as the installer: reject at source creation instead of failing
        # later at install time with a saved, unusable source.
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}',self.remote):
            raise ValueError(tr('Remote Flatpak invalide (ex. flathub, flathub-beta)', 'Invalid Flatpak remote (e.g. flathub, flathub-beta)'))
    def describe(self):return {'id':self.id,'name':self.name,'enabled':self.enabled,'type':'flathub','remote':self.remote,'api':API,'flatpak':shutil.which('flatpak') or ''}
    @staticmethod
    def normalize(meta,provider_id,remote='flathub'):
        if not isinstance(meta,dict):return None
        appid=str(meta.get('id') or meta.get('app_id') or meta.get('flatpakAppId') or meta.get('flatpak_app_id') or '')
        if not APPID_RE.fullmatch(appid) or len(appid)>255:return None
        releases=meta.get('releases') or []
        version=str((releases[0].get('version') if releases and isinstance(releases[0],dict) else '') or meta.get('version') or '')
        icon=meta.get('icon') or ''
        art={'icon':icon,'cover':icon} if isinstance(icon,str) and icon.startswith('https://') else {}
        origin=str(meta.get('origin') or remote or 'flathub')
        return {'provider':provider_id,'id':appid,'title':str(meta.get('name') or appid),'version':version,
                'description':_plain(meta.get('summary') or meta.get('description')),'kind':'flatpak','runner':'native',
                'flatpak_app_id':appid,'flatpak_remote':origin,'artwork':art,
                'developers':[str(meta.get('developer_name'))] if meta.get('developer_name') else [],
                'genres':[str(x) for x in (meta.get('categories') or []) if x]}
    def _installed_rows(self):
        """Return both user and system Flatpak apps.

        `flatpak list` defaults to both scopes. An earlier version used --user, so system apps
        preinstalled by the distro were invisible during catalog sync even though the
        installer/verify paths already understood them.
        """
        flatpak=shutil.which('flatpak')
        if not flatpak:return []
        cmd=[flatpak,'list','--app','--columns=application,name,version,origin,installation']; r=(self.user.run(cmd,capture_output=True,text=True,timeout=25) if self.user else subprocess.run(cmd,capture_output=True,text=True,timeout=25))
        if r.returncode:return []
        out=[];seen=set()
        for line in r.stdout.splitlines():
            cols=line.split('\t')
            if not cols or not APPID_RE.fullmatch(cols[0] or ''):continue
            appid=cols[0]
            # If the same app exists in both scopes, prefer the first/current row and
            # expose it once in the persistent Steam catalog.
            if appid in seen:continue
            seen.add(appid)
            out.append({'id':appid,'name':cols[1] if len(cols)>1 and cols[1] else appid,
                        'version':cols[2] if len(cols)>2 else '',
                        'origin':cols[3] if len(cols)>3 and cols[3] else self.remote,
                        'installation':cols[4] if len(cols)>4 else ''})
        return out
    async def _appstream(self,appid):
        if appid in self._cache and time.time()-self._fetched.get(appid,0)<1800:return self._cache[appid]
        def fetch():
            d,_=fetch_json(f'{API}/appstream/{quote(appid,safe="")}',headers={'User-Agent':'GameDeck/2.2','Accept':'application/json'},timeout=15)
            return d
        d=await asyncio.to_thread(fetch);self._cache[appid]=d;self._fetched[appid]=time.time();return d
    async def search(self,q):
        q=(q or '').strip()
        if not q:
            # Catalog sync should not flood Steam with every Flathub package. It
            # contributes apps already installed in either user or system scope;
            # free-text search still queries the complete remote catalogue on demand.
            return [x for x in (self.normalize(v,self.id,v.get('origin') or self.remote) for v in await asyncio.to_thread(self._installed_rows)) if x]
        def query():
            d,_=fetch_json_request(f'{API}/search',method='POST',payload={'query':q,'filters':[]},headers={'User-Agent':'GameDeck/2.2'},timeout=15,max_bytes=8*1024*1024)
            return d
        out=[]
        try:
            doc=await asyncio.to_thread(query)
            for row in _rows(doc)[:50]:
                n=self.normalize(row,self.id,self.remote)
                if n:out.append({k:n.get(k) for k in ('provider','id','title','version','description','runner','artwork','developers','genres')})
        except Exception:
            # The website search endpoint is not a public compatibility promise.
            # Fall back to Flatpak's own remote metadata whenever possible.
            flatpak=shutil.which('flatpak')
            if flatpak:
                def remote_rows():
                    cmd=[flatpak,'remote-ls',self.remote,'--app','--columns=application,name,version,description']; r=(self.user.run(cmd,capture_output=True,text=True,timeout=45) if self.user else subprocess.run(cmd,capture_output=True,text=True,timeout=45))
                    if r.returncode:return []
                    rows=[]
                    needle=q.casefold()
                    for line in r.stdout.splitlines():
                        cols=line.split('\t');text=' '.join(cols).casefold()
                        if needle not in text:continue
                        if cols and cols[0]:rows.append({'id':cols[0],'name':cols[1] if len(cols)>1 else cols[0],'version':cols[2] if len(cols)>2 else '', 'summary':cols[3] if len(cols)>3 else ''})
                        if len(rows)>=50:break
                    return rows
                for row in await asyncio.to_thread(remote_rows):
                    n=self.normalize(row,self.id,self.remote)
                    if n:out.append({k:n.get(k) for k in ('provider','id','title','version','description','runner','artwork','developers','genres')})
        return out
    async def resolve(self,gid):
        gid=str(gid or '')
        if not APPID_RE.fullmatch(gid):return None
        try:
            d=await self._appstream(gid)
            n=self.normalize(d,self.id,self.remote)
            if n:return n
        except Exception:
            pass
        # Offline/API fallback for already-installed apps: repair/wrapping must keep
        # working when flathub.org is temporarily unavailable.
        rows=await asyncio.to_thread(self._installed_rows)
        row=next((x for x in rows if x.get('id')==gid),None)
        return self.normalize(row,self.id,(row or {}).get('origin') or self.remote) if row else None
