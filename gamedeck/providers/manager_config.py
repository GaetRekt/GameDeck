import json
import urllib.parse
from pathlib import Path

from ..core.redaction import redact_text

from .manager_shared import CONFIG_TYPES, MAX_IMPORT_BYTES, MAX_IMPORT_PROVIDERS, RESERVED_IDS
from ..core.i18n import tr


class ProviderConfigMixin:
    def _row_from_config(self,cfg,*,enabled=True):
        cfg=dict(cfg or {});typ=cfg.get('type','auto');base={'id':cfg['id'],'name':cfg.get('name') or cfg['id'],'enabled':bool(enabled)}
        if typ=='localfolder':
            p=Path(str(cfg.get('path',''))).expanduser()
            if not p.is_absolute() or not p.is_dir():raise ValueError('Local folder must be an existing absolute directory')
            storage=getattr(self,'storage',None)
            if storage is not None and not storage.external_path_available(p):raise ValueError('Local folder volume is not mounted')
            return {**base,'type':typ,'path':str(p)}
        if typ=='itch':return {**base,'type':'itch','butler_path':str(cfg.get('butler_path',''))}
        if typ=='gog':return {**base,'type':'gog','auth_path':str(cfg.get('auth_path','')),'gogdl_path':str(cfg.get('gogdl_path',''))}
        if typ=='flathub':return {**base,'type':'flathub','remote':str(cfg.get('remote') or 'flathub')}
        if typ=='plugin':
            # Only packages installed by the signed registry can be referenced; their
            # integrity fields always come from the registry state.
            reg=self._registry_row(cfg.get('id'))
            if not reg:raise ValueError(tr('Provider plugin non installé via le registre signé', 'Provider plugin not installed through the signed registry'))
            cfg={**cfg,'package_path':reg.get('path'),'entrypoint':reg.get('entrypoint'),'class':reg.get('class'),'version':reg.get('version'),
                 'capabilities':reg.get('capabilities') or [],'permissions':reg.get('permissions') or [],'tree_sha256':reg.get('tree_sha256'),
                 'gamedeck_min':reg.get('gamedeck_min') or '','gamedeck_max':reg.get('gamedeck_max') or ''}
            package=Path(str(cfg.get('package_path') or '')).expanduser();root=(self.settings_dir/'provider-packages').resolve()
            try:rp=package.resolve()
            except OSError:raise ValueError(tr('Package provider introuvable', 'Provider package not found'))
            if rp!=root and root not in rp.parents:raise ValueError(tr('Package provider hors registre du Catalogue', 'Provider package outside the Catalog registry'))
            return {**base,'type':'plugin','package_path':str(rp),'entrypoint':str(cfg.get('entrypoint') or 'provider.py'),'class':str(cfg.get('class') or 'Provider'),'version':str(cfg.get('version') or ''),'capabilities':list(cfg.get('capabilities') or []),'permissions':list(cfg.get('permissions') or []),'tree_sha256':str(cfg.get('tree_sha256') or ''),'gamedeck_min':str(cfg.get('gamedeck_min') or ''),'gamedeck_max':str(cfg.get('gamedeck_max') or '')}
        url=str(cfg.get('url',''))
        if not url.startswith('https://'):raise ValueError('HTTPS required')
        if typ=='auto':typ=self._detect_remote(url)
        if typ=='romdeck':
            raise ValueError(tr('Catalogue ROMDeck détecté : les sources ROM/BIOS/firmware vont dans Jeux rétro · ROMDeck', 'ROMDeck catalogue detected: use ROMDeck for ROM/BIOS/firmware sources'))
        row={**base,'type':typ,'url':url};resolver=str(cfg.get('resolver_url') or '').strip()
        if typ=='manifest' and resolver:
            try:rp=urllib.parse.urlsplit(resolver)
            except ValueError:rp=None
            if (not rp or rp.scheme!='https' or not rp.hostname or rp.username is not None or rp.password is not None
                or len(resolver)>2048 or any(c in resolver for c in ' \t\r\n\x00')):raise ValueError('GameSourceHub resolver URL must use HTTPS without credentials')
            row['resolver_url']=resolver
        return row

    def add_config(self,cfg):
        cfg=dict(cfg or {});err=self._validate_common(cfg)
        if err:return {'ok':False,'error':err}
        try:row=self._row_from_config(cfg,enabled=True);self._build(row)
        except Exception as e:return {'ok':False,'error':redact_text(e)}
        rows=[r for r in self._rows() if r.get('id')!=row['id']];rows.append(row);self._save(rows);return {'ok':True,'type':row['type']}

    def validate_and_add_config(self,cfg):
        cfg=dict(cfg or {})
        tested=self.test_config({**cfg,'_ephemeral':True})
        if not tested.get('ok'):
            return {**tested,'saved':False}
        # Reuse the type already proven by test_config. For type=auto this avoids
        # a second network fetch/detection between "Tester" and "Ajouter".
        validated=dict(cfg)
        resolved=str(tested.get('type') or '')
        if str(validated.get('type') or 'auto')=='auto' and resolved in CONFIG_TYPES and resolved!='auto':
            validated['type']=resolved
        added=self.add_config(validated)
        if not added.get('ok'):
            return {**added,'tested':tested,'saved':False}
        pid=str(cfg.get('id') or '')
        if pid:self.note_health(pid,ok=True,count=tested.get('count'),event='test')
        return {**added,'saved':True,'tested':tested,'count':tested.get('count'),'elapsed_ms':tested.get('elapsed_ms')}

    def get_config(self,pid):
        r=next((dict(x) for x in self._rows() if x.get('id')==pid),None)
        return {'ok':True,'config':r} if r else {'ok':False,'error':'Provider not found'}

    def update_config(self,pid,cfg):
        old=next((r for r in self._rows() if r.get('id')==pid),None)
        if not old:return {'ok':False,'error':'Provider not found'}
        merged={**old,**dict(cfg or {}),'id':pid};err=self._validate_common(merged)
        if err:return {'ok':False,'error':err}
        # Instantiate before saving: an invalid edit (e.g. a non-GitHub URL on a GitHub
        # source) used to be saved, then fail at load() and silently drop the source.
        try:row=self._row_from_config(merged,enabled=old.get('enabled',True));self._build(row)
        except Exception as e:return {'ok':False,'error':redact_text(e)}
        rows=[r for r in self._rows() if r.get('id')!=pid]+[row];self._save(rows);return {'ok':True,'type':row['type'],'config':row}

    def validate_and_update_config(self,pid,cfg):
        old=next((r for r in self._rows() if r.get('id')==pid),None)
        if not old:return {'ok':False,'error':'Provider not found','saved':False}
        merged={**old,**dict(cfg or {}),'id':pid}
        tested=self.test_config({**merged,'_ephemeral':True})
        if not tested.get('ok'):
            return {**tested,'saved':False}
        validated=dict(cfg or {})
        resolved=str(tested.get('type') or '')
        if str(merged.get('type') or 'auto')=='auto' and resolved in CONFIG_TYPES and resolved!='auto':
            validated['type']=resolved
        updated=self.update_config(pid,validated)
        if not updated.get('ok'):
            return {**updated,'tested':tested,'saved':False}
        self.note_health(pid,ok=True,count=tested.get('count'),event='test')
        return {**updated,'saved':True,'tested':tested,'count':tested.get('count'),'elapsed_ms':tested.get('elapsed_ms')}

    def add(self,pid,name,url,typ='auto'):return self.add_config({'id':pid,'name':name,'url':url,'type':typ})

    def test(self,url,typ='auto'):return self.test_config({'id':'test','url':url,'type':typ})

    def test_existing(self,pid):
        r=self.get_config(pid)
        if not r.get('ok'):return r
        return self.test_config(r['config'])

    def remove(self,pid):
        if pid in RESERVED_IDS:return {'ok':False,'error':'Built-in provider'}
        self._save([r for r in self._rows() if r.get('id')!=pid])
        def mut(d):
            if isinstance(d,dict):d.pop(pid,None)
        self.health_store.mutate(mut);return {'ok':True}

    def move(self,pid,delta):
        """Source priority = position in providers.json. Catalogue rows list their
        sources in provider order, and that order breaks ties between releases of equal date."""
        rows=self._rows();idx=next((i for i,r in enumerate(rows) if r.get('id')==pid),None)
        if idx is None:return {'ok':False,'error':'Provider not found'}
        try:step=int(delta)
        except (TypeError,ValueError):return {'ok':False,'error':tr('Déplacement invalide', 'Invalid move')}
        new=max(0,min(len(rows)-1,idx+(1 if step>0 else -1 if step<0 else 0)))
        if new!=idx:
            row=rows.pop(idx);rows.insert(new,row);self._save(rows)
        return {'ok':True,'position':new+1,'count':len(rows),'moved':new!=idx}

    def toggle(self,pid,enabled):
        rows=self._rows();found=False
        for r in rows:
            if r.get('id')==pid:r['enabled']=bool(enabled);found=True
        if not found:return {'ok':False,'error':'Provider not found'}
        self._save(rows);return {'ok':True}

    def export_config(self):return json.dumps(self._rows(),indent=2)

    def import_config(self,text):
        text=str(text or '')
        if len(text.encode('utf-8',errors='ignore'))>MAX_IMPORT_BYTES:
            return {'ok':False,'error':tr(f'Sauvegarde trop volumineuse (max {MAX_IMPORT_BYTES//(1024*1024)} MiB)', f'Backup too large (max {MAX_IMPORT_BYTES//(1024*1024)} MiB)'),'preserved':True}
        try:rows=json.loads(text)
        except Exception as e:return {'ok':False,'error':tr(f'JSON invalide : {e}', f'Invalid JSON: {e}')}
        if not isinstance(rows,list):return {'ok':False,'error':'Expected JSON array'}
        if len(rows)>MAX_IMPORT_PROVIDERS:
            return {'ok':False,'error':tr(f'Trop de sources dans la sauvegarde (max {MAX_IMPORT_PROVIDERS})', f'Too many sources in the backup (max {MAX_IMPORT_PROVIDERS})'),'preserved':True}
        clean=[];seen=set();errors=[]
        for idx,r in enumerate(rows,1):
            if not isinstance(r,dict):
                errors.append(tr(f'#{idx}: entree non objet', f'#{idx}: entry is not an object'));continue
            typ=r.get('type')
            if typ not in CONFIG_TYPES:
                errors.append(tr(f'#{idx} {r.get("id") or "?"}: type non supporte ({typ})', f'#{idx} {r.get("id") or "?"}: unsupported type ({typ})'));continue
            err=self._validate_common(r)
            if err:
                errors.append(f'#{idx} {r.get("id") or "?"}: {err}');continue
            pid=str(r.get('id'))
            if pid in seen:
                errors.append(tr(f'#{idx} {pid}: identifiant duplique', f'#{idx} {pid}: duplicate identifier'));continue
            try:
                row=self._row_from_config(r,enabled=r.get('enabled',True))
                # Validate provider construction before touching the current configuration.
                # Restore is transactional: one bad GitHub URL/local folder must not silently
                # delete all valid existing sources by replacing them with a partial import.
                self._build(row)
                clean.append(row);seen.add(pid)
            except Exception as e:
                errors.append(f'#{idx} {pid}: {e}')
        if errors:
            return {'ok':False,'error':tr('Sauvegarde refusee : ', 'Backup refused: ')+ ' | '.join(errors[:8]),'errors':errors[:32],'count':len(clean),'preserved':True}
        self._save(clean)
        valid=set(seen)
        def prune(d):
            if isinstance(d,dict):
                for key in list(d):
                    if key not in valid:d.pop(key,None)
        self.health_store.mutate(prune)
        return {'ok':True,'count':len(clean)}

    def export_file(self,path):
        from ..core.user_context import active,safe_write_text
        p=Path(path).expanduser();ctx=active()
        storage=getattr(self,'storage',None)
        if storage is not None and not storage.external_path_available(p):return {'ok':False,'error':tr(f'Volume de destination indisponible : {p}', f'Destination drive unavailable: {p}')}
        try:
            if ctx is not None:
                err=ctx.path_error(p.parent)
                if err:return {'ok':False,'error':err}
                ctx.ensure_dir(p.parent)
            else:
                p.parent.mkdir(parents=True,exist_ok=True)
            safe_write_text(p,self.export_config(),0o600)
        except (OSError,PermissionError) as e:return {'ok':False,'error':redact_text(e)}
        return {'ok':True,'path':str(p),'count':len(self._rows())}

    def import_file(self,path):
        p=Path(path)
        storage=getattr(self,'storage',None)
        if storage is not None and not storage.external_path_available(p):return {'ok':False,'error':tr(f'Volume de sauvegarde indisponible : {p}', f'Backup drive unavailable: {p}')}
        if p.is_symlink() or not p.is_file():return {'ok':False,'error':tr('Fichier de sauvegarde introuvable', 'Backup file not found')}
        try:
            if p.stat().st_size>MAX_IMPORT_BYTES:return {'ok':False,'error':tr(f'Sauvegarde trop volumineuse (max {MAX_IMPORT_BYTES//(1024*1024)} MiB)', f'Backup too large (max {MAX_IMPORT_BYTES//(1024*1024)} MiB)')}
        except OSError as e:return {'ok':False,'error':redact_text(e)}
        from ..core.user_context import active
        ctx=active();err=ctx.file_error(p) if ctx is not None else ''
        if err:return {'ok':False,'error':err}
        from ..core.user_io import safe_read_text
        return self.import_config(safe_read_text(p,ctx=ctx,max_bytes=MAX_IMPORT_BYTES,encoding='utf-8'))
