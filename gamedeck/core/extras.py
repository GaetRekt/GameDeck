import asyncio, json, os, re, subprocess, time
from pathlib import Path
from .store import JsonStore
from .redaction import redact_text
from .source_identity import normalized_identity, same_identity
from .i18n import tr

class CatalogExtras:
    """Provider-aware extras that never invent unsupported capabilities."""
    def __init__(self,path,catalog,providers,library,logs,user_context=None,storage=None):
        self.store=JsonStore(path,{"games":{}});self.catalog=catalog;self.providers=providers;self.library=library;self.logs=logs;self.user=user_context;self.storage=storage
    def _doc(self):
        d=self.store.load();d.setdefault('games',{});return d
    DEFAULT_CONFIG={"save_path":"","dlcs":[],"auto_update":"inherit","update_channel":{}}
    def config(self,catalog_id):
        cfg=dict(self.DEFAULT_CONFIG);raw=self._doc()['games'].get(catalog_id,{})
        if isinstance(raw,dict):cfg.update(raw)
        if cfg.get('auto_update') not in {'inherit','on','off'}:cfg['auto_update']='inherit'
        if not isinstance(cfg.get('update_channel'),dict):cfg['update_channel']={}
        return cfg

    @staticmethod
    def source_channel(src):
        src=src if isinstance(src,dict) else {}
        recipe=src.get('recipe') if isinstance(src.get('recipe'),dict) else {}
        origin=str(src.get('origin_source') or recipe.get('origin_source') or '').strip()[:160]
        source_id=str(src.get('source_id') or '').strip()[:180]
        sid=str(source_id or src.get('catalog_source_id') or src.get('id') or '').strip()
        provider=str(src.get('provider') or '').strip()[:120]
        if src.get('source_identity') is not None:
            return {'provider':provider,'origin_source':origin,'label':origin or provider or 'Source inconnue','source_identity':normalized_identity(src['source_identity'])}
        hay=(origin+' '+sid).casefold()
        aliases=(('linuxrulez',('linuxrulez','linux rulez')),('steamrip',('steamrip','steam rip')),('online-fix',('online-fix','onlinefix','online fix')),('gog-revived',('gog-revived','gog revived')),('gog',('gog',)),('fitgirl',('fitgirl',)),('dodi',('dodi',)),('torrminatorr',('torrminatorr',)))
        canonical=next((name for name,needles in aliases if any(x in hay for x in needles)),'')
        parts=re.split(r'(?:-btih:|-url_|::method:)',sid,maxsplit=1) if sid else []
        transport_family=parts[0][:180] if len(parts)>1 else ''
        family=canonical or transport_family
        label=canonical or origin or transport_family or provider or 'source inconnue'
        return {k:v for k,v in {'source_id':source_id,'origin_source':origin,'source_family':family,'provider':provider,'label':label}.items() if v}

    @classmethod
    def channel_matches(cls,src,channel):
        if not isinstance(channel,dict) or not channel:return True
        got=cls.source_channel(src)
        if channel.get('provider') and got.get('provider')!=channel.get('provider'):return False
        if channel.get('source_identity') is not None or got.get('source_identity') is not None:
            return same_identity(channel.get('source_identity'), got.get('source_identity'))
        if channel.get('release_id'):return str(channel['release_id']) in {str(src.get('id') or ''), *map(str,src.get('alias_source_ids') or [])}
        # source_family is deliberately canonical when possible (LinuxRuleZ, SteamRIP,
        # Online-Fix…). This survives harmless scraper label variations such as
        # "Torrminatorr / LinuxRuleZ" -> "LinuxRuleZ" without switching ecosystem.
        if channel.get('source_id') and got.get('source_id'):
            return str(got['source_id']).casefold()==str(channel['source_id']).casefold()
        if channel.get('source_family'):
            return str(got.get('source_family') or '').casefold()==str(channel['source_family']).casefold()
        if channel.get('origin_source'):return str(got.get('origin_source') or '').casefold()==str(channel['origin_source']).casefold()
        if channel.get('source_id'):return False
        if channel.get('provider'):return str(got.get('provider') or '')==str(channel['provider'])
        return True

    def remember_update_channel(self,catalog_id,src):
        channel=self.source_channel(src)
        if not channel:return {'ok':False,'error':tr('Source sans identité exploitable', 'Source without a usable identity')}
        return self.update(catalog_id,{'update_channel':channel})
    def update(self,catalog_id,patch):
        if not self.catalog.get(catalog_id):return {'ok':False,'error':'Catalog entry not found'}
        patch=patch if isinstance(patch,dict) else {}
        with self.store.lock:
            d=self._doc();cfg=dict(d['games'].get(catalog_id,{}))
            if 'save_path' in patch:cfg['save_path']=str(patch.get('save_path') or '')
            if 'dlcs' in patch and isinstance(patch.get('dlcs'),list):cfg['dlcs']=[str(x) for x in patch['dlcs'] if str(x).isdigit()]
            if 'auto_update' in patch:
                mode=str(patch.get('auto_update') or 'inherit').strip().casefold();cfg['auto_update']=mode if mode in {'inherit','on','off'} else 'inherit'
            if 'update_channel' in patch:
                raw=patch.get('update_channel');cfg['update_channel']={str(k):str(v)[:180] for k,v in raw.items() if k in {'source_id','origin_source','source_family','provider','label'} and str(v).strip()} if isinstance(raw,dict) else {}
            if 'update_channel' in patch and isinstance(patch['update_channel'],dict) and patch['update_channel'].get('source_identity') is not None:cfg['update_channel']['source_identity']=normalized_identity(patch['update_channel']['source_identity'])
            d['games'][catalog_id]=cfg;self.store.save(d)
        return {'ok':True,'config':cfg}
    def save_paths(self):
        """{catalog_id: save_path} for configured games, from a single read."""
        return {cid:str(cfg.get('save_path') or '').strip() for cid,cfg in (self._doc().get('games') or {}).items()
                if isinstance(cfg,dict) and str(cfg.get('save_path') or '').strip()}
    def _gog_context(self,catalog_id):
        e=self.catalog.get(catalog_id)
        if not e:return None
        src=None
        preferred=e.get('installed_source')
        for s in e.get('sources') or []:
            p=self.providers.providers.get(str(s.get('provider') or ''))
            if p and getattr(p,'type','')=='gog' and (not preferred or s.get('provider')==preferred):src=s;break
        if not src:
            for s in e.get('sources') or []:
                p=self.providers.providers.get(str(s.get('provider') or ''))
                if p and getattr(p,'type','')=='gog':src=s;break
        if not src:return None
        p=self.providers.providers.get(str(src.get('provider')))
        if not p or not getattr(p,'gogdl_path','') or not getattr(p,'auth_path',''):return None
        raw=str(src.get('base_id') or src.get('external_id') or src.get('id') or '').split('::',1)[0]
        installed=self.library.get(e.get('installed_game_id')) if e.get('installed_game_id') else None
        platform=(installed or {}).get('gog_platform') or src.get('gog_platform') or 'windows'
        return {'entry':e,'source':src,'provider':p,'product_id':raw,'platform':platform}
    def capabilities(self,catalog_id):
        e=self.catalog.get(catalog_id);cfg=self.config(catalog_id);gog=self._gog_context(catalog_id)
        ach=[]
        if e:
            for s in e.get('sources') or []:
                for a in (s.get('achievements') or []):
                    if isinstance(a,dict):ach.append(a)
        return {'cloud':bool(gog),'dlc':bool(gog),'achievements':bool(ach),'achievement_count':len(ach),'save_path':cfg.get('save_path',''),'selected_dlcs':cfg.get('dlcs',[])}
    def achievements(self,catalog_id):
        e=self.catalog.get(catalog_id);out=[];seen=set()
        if not e:return []
        for s in e.get('sources') or []:
            for a in s.get('achievements') or []:
                if not isinstance(a,dict):continue
                key=str(a.get('id') or a.get('name') or a.get('title') or len(out))
                if key in seen:continue
                seen.add(key);out.append({'id':key,'name':a.get('name') or a.get('title') or key,'description':a.get('description',''),'unlocked':bool(a.get('unlocked',False)),'icon':a.get('icon','')})
        return out
    @staticmethod
    def _json_from_stdout(text):
        text=(text or '').strip()
        try:return json.loads(text)
        except Exception:pass
        for line in reversed(text.splitlines()):
            line=line.strip()
            if not line or line[0] not in '[{':continue
            try:return json.loads(line)
            except Exception:pass
        raise ValueError('gogdl did not return JSON')
    def _gog_run(self,ctx,args,timeout=120):
        p=ctx['provider'];env=os.environ.copy();env['GOGDL_CONFIG_PATH']=str(getattr(p,'gog_config_path',''))
        cmd=[str(p.gogdl_path),'--auth-config-path',str(p.auth_path),*args]
        r=(self.user.run(cmd,env=env,capture_output=True,text=True,timeout=timeout,check=False) if self.user else subprocess.run(cmd,env=env,capture_output=True,text=True,timeout=timeout,check=False))
        if r.returncode:raise RuntimeError((r.stderr or r.stdout or f'gogdl exit {r.returncode}')[-1200:])
        return r.stdout
    async def gog_info(self,catalog_id):
        ctx=self._gog_context(catalog_id)
        if not ctx:return {'ok':False,'error':'GOG/gogdl unavailable for this game'}
        try:
            out=await asyncio.to_thread(self._gog_run,ctx,['info',ctx['product_id'],'--os',ctx['platform'],'--lang','en-US'])
            doc=self._json_from_stdout(out);return {'ok':True,'info':doc}
        except Exception as e:return {'ok':False,'error':redact_text(e)}
    @staticmethod
    def _extract_dlcs(doc):
        candidates=[];_dlc_lists(doc,candidates);out=[];seen=set()
        for x in candidates:
            if not isinstance(x,dict):continue
            did=x.get('id') or x.get('product_id') or x.get('productId') or x.get('gameId')
            if did is None:continue
            did=str(did)
            if did in seen:continue
            seen.add(did);out.append({'id':did,'title':x.get('title') or x.get('name') or did,'version':x.get('version') or ''})
        return out
    async def dlcs(self,catalog_id):
        r=await self.gog_info(catalog_id)
        if not r.get('ok'):return r
        cfg=await asyncio.to_thread(self.config,catalog_id)
        return {'ok':True,'dlcs':self._extract_dlcs(r.get('info')),'selected':cfg.get('dlcs',[])}
    async def apply_dlcs(self,catalog_id):
        ctx,e,cfg=await asyncio.gather(
            asyncio.to_thread(self._gog_context,catalog_id),
            asyncio.to_thread(self.catalog.get,catalog_id),
            asyncio.to_thread(self.config,catalog_id),
        )
        if not ctx or not e or not e.get('installed_game_id'):return {'ok':False,'error':'Installed GOG game required'}
        game=await asyncio.to_thread(self.library.get,e['installed_game_id'])
        if not game:return {'ok':False,'error':'Installed library entry missing'}
        install_dir=game.get('install_dir')
        if not install_dir:return {'ok':False,'error':'Install directory missing'}
        if self.storage is not None and not await asyncio.to_thread(self.storage.external_path_available,install_dir):
            return {'ok':False,'error':tr(f'Volume du jeu indisponible : {install_dir}', f'Game drive unavailable: {install_dir}')}
        p=ctx['provider'];support=Path(getattr(p,'gog_config_path',''))/'heroic_gogdl'/'gog-support'/ctx['product_id']
        if self.user: await asyncio.to_thread(self.user.ensure_dir,support)
        else: await asyncio.to_thread(support.mkdir,parents=True,exist_ok=True)
        selected=cfg.get('dlcs') or []
        args=['update',ctx['product_id'],'--platform',ctx['platform'],'--path',str(install_dir),'--support',str(support)]
        args += ['--with-dlcs','--dlcs',','.join(selected)] if selected else ['--skip-dlcs']
        args += ['--lang','en-US']
        try:
            await asyncio.to_thread(self._gog_run,ctx,args,3600);return {'ok':True,'dlcs':selected}
        except Exception as e:return {'ok':False,'error':redact_text(e)}
    async def cloud_sync(self,catalog_id,direction):
        ctx,cfg=await asyncio.gather(asyncio.to_thread(self._gog_context,catalog_id),asyncio.to_thread(self.config,catalog_id))
        if not ctx:return {'ok':False,'error':'GOG/gogdl unavailable for this game'}
        save=Path(str(cfg.get('save_path') or '')).expanduser()
        if not save.is_absolute():return {'ok':False,'error':'Configure an absolute save path first'}
        if direction not in {'pull','push'}:return {'ok':False,'error':'direction must be pull or push'}
        if self.storage is not None and not await asyncio.to_thread(self.storage.external_path_available,save):
            return {'ok':False,'error':tr(f'Volume contenant les sauvegardes indisponible : {save}', f'Drive holding the saves unavailable: {save}')}
        if self.user:
            err=self.user.path_error(save)
            if err:return {'ok':False,'error':err}
            try:await asyncio.to_thread(self.user.ensure_dir,save)
            except (OSError,PermissionError) as e:return {'ok':False,'error':redact_text(e)}
        else:await asyncio.to_thread(save.mkdir,parents=True,exist_ok=True)
        args=['save-sync',str(save),ctx['product_id'],'--os',ctx['platform'],'--ts',str(time.time()),'--name','saves']
        args += ['--force-download'] if direction=='pull' else ['--force-upload']
        try:
            out=await asyncio.to_thread(self._gog_run,ctx,args,1800);return {'ok':True,'direction':direction,'output':out[-1000:]}
        except Exception as e:return {'ok':False,'error':redact_text(e)}


def _dlc_lists(x,found):
    """Every list named « dlcs » or « dlc » anywhere in a document, in the order they are met. At module level: nested
    in `_extract_dlcs` and naming itself, it was a reference cycle left by each call."""
    if isinstance(x,dict):
        for k,v in x.items():
            if str(k).lower() in {'dlcs','dlc'} and isinstance(v,list):found.extend(v)
            _dlc_lists(v,found)
    elif isinstance(x,list):
        for y in x:_dlc_lists(y,found)
