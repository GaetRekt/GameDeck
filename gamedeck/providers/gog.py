import asyncio, json, os, shutil, subprocess, threading, time, urllib.parse
from pathlib import Path
from .base import Provider
from ..core.secure_fetch import fetch_json
from ..core.i18n import tr

def locate_heroic_auth(home,configured=''):
    if configured:
        p=Path(configured).expanduser()
        if p.is_file():return str(p)
    home=Path(home)
    for p in (home/'.config/heroic/gog_store/auth.json',home/'.var/app/com.heroicgameslauncher.hgl/config/heroic/gog_store/auth.json'):
        if p.is_file():return str(p)
    return ''

def locate_gogdl_config(home):
    home=Path(home)
    for p in (home/'.config/heroic/gogdlConfig',home/'.var/app/com.heroicgameslauncher.hgl/config/heroic/gogdlConfig'):
        if p.exists():return str(p)
    return str(home/'.config/heroic/gogdlConfig')

def locate_gogdl(home,configured=''):
    if configured:
        p=Path(configured).expanduser()
        if p.is_file():return str(p)
    managed=Path(home)/'.local/share/gamedeck/tools/gogdl-managed/bin/gogdl'
    if managed.is_file() and not managed.is_symlink() and os.access(managed,os.X_OK):return str(managed)
    p=shutil.which('gogdl')
    if p:return p
    home=Path(home)
    exact=[
      home/'.local/share/gamedeck/tools/gogdl/bin/gogdl',
      Path('/usr/share/heroic/resources/app.asar.unpacked/build/bin/x64/linux/gogdl'),
      Path('/opt/Heroic/resources/app.asar.unpacked/build/bin/x64/linux/gogdl'),
      Path('/opt/heroic/resources/app.asar.unpacked/build/bin/x64/linux/gogdl'),
      home/'.local/share/flatpak/app/com.heroicgameslauncher.hgl/current/active/files/bin/heroic/resources/app.asar.unpacked/build/bin/x64/linux/gogdl',
      Path('/var/lib/flatpak/app/com.heroicgameslauncher.hgl/current/active/files/bin/heroic/resources/app.asar.unpacked/build/bin/x64/linux/gogdl'),
    ]
    for p in exact:
        if p.is_file() and os.access(p,os.X_OK):return str(p)
    roots=[Path('/usr/share/heroic'),Path('/opt/Heroic'),Path('/opt/heroic'),Path('/usr/lib/heroic'),home/'.local/share/flatpak/app/com.heroicgameslauncher.hgl',Path('/var/lib/flatpak/app/com.heroicgameslauncher.hgl')]
    # Dependency status is opened from Gaming Mode and must be bounded. A raw
    # Path.rglob() under Flatpak/Heroic can traverse tens of thousands of files and
    # leave the page apparently empty. Common layouts above stay exact; this is only
    # a conservative fallback for unusual package layouts.
    max_dirs=800;seen_dirs=0
    for root in roots:
        if not root.is_dir():continue
        base_depth=len(root.parts)
        try:
            for current,dirs,files in os.walk(root):
                seen_dirs+=1
                depth=len(Path(current).parts)-base_depth
                if depth>=8:dirs[:]=[]
                if 'gogdl' in files:
                    candidate=Path(current)/'gogdl'
                    if candidate.is_file() and os.access(candidate,os.X_OK):return str(candidate)
                if seen_dirs>=max_dirs:return ''
        except OSError:
            continue
    return ''

class GogHeroicProvider(Provider):
    def __init__(self,cfg,home,user_context=None):
        self.id=cfg['id'];self.name=cfg.get('name') or 'GOG';self.enabled=cfg.get('enabled',True);self.type='gog';self.home=Path(home)
        self.auth_path=locate_heroic_auth(home,cfg.get('auth_path',''));self.gogdl_path=locate_gogdl(home,cfg.get('gogdl_path',''));self.gog_config_path=locate_gogdl_config(home);self.user=user_context;self._cache={};self._tok=None;self._tok_until=0;self._tok_lock=threading.Lock()
    def describe(self):return {'id':self.id,'name':self.name,'enabled':self.enabled,'type':'gog','auth_path':self.auth_path,'gogdl_path':self.gogdl_path,'gog_config_path':self.gog_config_path,'connected':bool(self.auth_path and self.gogdl_path)}
    def _env(self):
        e=os.environ.copy();e['GOGDL_CONFIG_PATH']=self.gog_config_path;return e
    CLIENT_ID='46899977096215655'
    @classmethod
    def _extract_token(cls,doc):
        """auth.json is flat in some Heroic versions and keyed by GOG client id in gogdl's format."""
        if not isinstance(doc,dict):return None,0
        node=doc if doc.get('access_token') else doc.get(cls.CLIENT_ID) if isinstance(doc.get(cls.CLIENT_ID),dict) else next((v for v in doc.values() if isinstance(v,dict) and v.get('access_token')),{})
        t=node.get('access_token') if isinstance(node,dict) else None
        try:exp=float(node.get('loginTime') or 0)+float(node.get('expires_in') or 0)
        except (TypeError,ValueError):exp=0
        return t,exp
    def _token(self):
        """Refresh through gogdl at most every ~10 min instead of spawning it for every HTTP call."""
        if not self.auth_path:raise RuntimeError(tr('Session GOG Heroic introuvable', 'Heroic GOG session not found'))
        with self._tok_lock:
            now=time.time()
            if self._tok and now<self._tok_until:return self._tok
            tok=None;exp=0
            if self.gogdl_path:
                try:
                    cmd=[self.gogdl_path,'--auth-config-path',self.auth_path,'auth']; r=(self.user.run(cmd,env=self._env(),capture_output=True,text=True,timeout=20,check=False) if self.user else subprocess.run(cmd,env=self._env(),capture_output=True,text=True,timeout=20,check=False))
                    for line in reversed((r.stdout or '').splitlines()):
                        line=line.strip()
                        if line.startswith('{'):
                            try:tok,exp=self._extract_token(json.loads(line))
                            except ValueError:pass
                            if tok:break
                except Exception:pass
            if not tok:
                try:
                    if self.user:
                        raw=self.user.read_text(self.auth_path,max_bytes=4*1024*1024,encoding='utf-8')
                    else:
                        from ..core.user_io import safe_read_text
                        raw=safe_read_text(self.auth_path,max_bytes=4*1024*1024,encoding='utf-8')
                    tok,exp=self._extract_token(json.loads(raw))
                except (OSError,PermissionError,ValueError):tok=None
            if not tok:raise RuntimeError(tr('Access token GOG absent dans la session Heroic', 'GOG access token missing from the Heroic session'))
            ttl=600 if not exp else max(60,min(600,exp-now-60))
            self._tok=tok;self._tok_until=now+ttl
            return tok
    def _get(self,url):
        doc,_=fetch_json(url,headers={'Authorization':'Bearer '+self._token(),'User-Agent':'GameDeck/2.2','Accept':'application/json'},timeout=20)
        return doc
    def _find(self,gid):
        p=self._cache.get(str(gid))
        if p:return p
        doc=self._get('https://embed.gog.com/account/getFilteredProducts?'+urllib.parse.urlencode({'mediaType':1,'page':1,'search':str(gid)}))
        return next((x for x in doc.get('products',[]) if str(x.get('id'))==str(gid)),None)
    def _platforms(self,p):
        works=p.get('worksOn') or {};out=[]
        if works.get('Linux'):out.append('linux')
        if works.get('Windows') or not out:out.append('windows')
        return out
    async def search(self,q):
        qs=urllib.parse.urlencode({'mediaType':1,'page':1,'sortBy':'title','search':str(q or '')})
        doc=await asyncio.to_thread(self._get,'https://embed.gog.com/account/getFilteredProducts?'+qs);out=[]
        for p in doc.get('products',[]):
            gid=str(p.get('id',''))
            if not gid:continue
            self._cache[gid]=p;img=p.get('image') or '';img=('https:'+img) if img.startswith('//') else img
            plats=self._platforms(p)
            out.append({'provider':self.id,'id':gid,'title':p.get('title') or p.get('slug') or gid,'version':'GOG · '+('/'.join(plats)),'artwork':{'cover':img} if img else {}})
        return out
    async def variants(self,gid):
        base=str(gid).split('::',1)[0];p=await asyncio.to_thread(self._find,base)
        if not p:return []
        img=p.get('image') or '';img=('https:'+img) if img.startswith('//') else img
        return [{'provider':self.id,'id':f'{base}::{platform}','base_id':base,'title':p.get('title') or base,'version':f'GOG · {platform}','gog_platform':platform,'artwork':{'cover':img} if img else {}} for platform in self._platforms(p)]
    async def resolve(self,gid):
        raw=str(gid);parts=raw.split('::',1);base=parts[0];requested=parts[1] if len(parts)>1 else ''
        p=await asyncio.to_thread(self._find,base)
        if not p or not self.gogdl_path:return None
        platforms=self._platforms(p);platform=requested if requested in platforms else platforms[0]
        img=p.get('image') or '';img=('https:'+img) if img.startswith('//') else img
        return {'provider':self.id,'id':f'gog-{base}','external_id':str(base),'title':p.get('title') or str(base),'version':f'GOG · {platform}','kind':'gogdl','runner':'native' if platform=='linux' else 'wine',
                'gog_platform':platform,'gogdl_path':self.gogdl_path,'gog_auth_path':self.auth_path,'gog_config_path':self.gog_config_path,'artwork':{'cover':img} if img else {}}
