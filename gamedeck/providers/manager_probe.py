import os
import shutil
import time
from pathlib import Path

from ..core.redaction import redact_text

from .gitea import GiteaReleaseProvider
from .github import GitHubReleaseProvider
from .itch import ItchProvider
from .gog import GogHeroicProvider
from .manager_shared import SOURCE_HTTP_HEADERS, CONFIG_TYPES, REMOTE_CATALOG_MAX_BYTES, SOURCE_PROBE_TIMEOUT
from .manager_probe_catalog import ItemCounter, probe_catalog
from ..core.i18n import tr


class ProviderProbeMixin:
    @staticmethod
    def _detect_remote_doc(url,doc=None):
        if str(url).lower().startswith(('https://github.com/','https://www.github.com/')):return 'github'
        # ROMDeck feeds are a distinct emulation catalogue domain. Never reinterpret
        # them as Hydra/GameSourceHub PC-game sources.
        if isinstance(doc,dict) and doc.get('schema')=='romdeck-source-v1' and isinstance(doc.get('games'),list):return 'romdeck'
        if isinstance(doc,dict) and ((doc.get('schema')==1 and isinstance(doc.get('games'),list)) or (doc.get('schema') in {'gamesourcehub-manifest-v1','gamesourcehub-index-v1'} and isinstance(doc.get('items'),list))):return 'manifest'
        return 'hydra'

    def _probe_catalog(self,url):
        # Streamed, arrays counted not kept (a 450 MiB catalogue no longer costs ~2 GiB).
        return probe_catalog(self._fetch_catalog_json,url,headers=SOURCE_HTTP_HEADERS,timeout=SOURCE_PROBE_TIMEOUT,max_bytes=REMOTE_CATALOG_MAX_BYTES)

    def _detect_remote(self,url):
        if str(url).lower().startswith(('https://github.com/','https://www.github.com/')):return 'github'
        doc,_,_=self._probe_catalog(url)
        return self._detect_remote_doc(url,doc)

    def _sample_local_folder(self,path,max_entries=2500,max_matches=100):
        """Fast/read-only source test: prove the directory is readable without walking a NAS forever."""
        root=Path(path).expanduser()
        if not root.is_absolute():return {'ok':False,'type':'localfolder','count':0,'error':tr('Choisir un dossier source avec un chemin absolu', 'Choose a source folder with an absolute path')}
        storage=getattr(self,'storage',None)
        if storage is not None and not storage.external_path_available(root):return {'ok':False,'type':'localfolder','count':0,'error':tr('Volume du dossier local non monté', 'Drive of the local folder not mounted')}
        if not root.is_dir():return {'ok':False,'type':'localfolder','count':0,'error':tr('Dossier introuvable', 'Folder not found')}
        from ..core.user_context import active
        ctx=active();err=ctx.path_error(root) if ctx is not None else ''
        if err:return {'ok':False,'type':'localfolder','count':0,'error':err}
        allowed={'.appimage','.sh','.run','.exe'};seen=0;matches=0;limited=False
        stack=[root]
        while stack and seen<max_entries and matches<max_matches:
            current=stack.pop()
            try:
                with os.scandir(current) as it:
                    for ent in it:
                        seen+=1
                        if seen>=max_entries:limited=True;break
                        try:
                            if ent.is_dir(follow_symlinks=False):stack.append(Path(ent.path))
                            elif ent.is_file(follow_symlinks=False) and Path(ent.name).suffix.lower() in allowed:
                                matches+=1
                                if matches>=max_matches:limited=True;break
                        except OSError:
                            continue
            except OSError as exc:
                if current==root:return {'ok':False,'type':'localfolder','count':0,'error':tr('Dossier illisible : ', 'Folder unreadable: ')+redact_text(exc)}
        return {'ok':True,'type':'localfolder','count':matches,'sampled_entries':seen,'limited':limited,'detail':(tr('Aperçu limité pour garder le test instantané', 'Preview limited to keep the test instant') if limited else tr('Dossier lisible', 'Folder readable'))}

    def test_config(self,cfg):
        cfg=dict(cfg or {});err=self._validate_common({**cfg,'id':cfg.get('id') or 'test'});typ=cfg.get('type','auto');started=time.monotonic();net_meta={}
        if err and 'provider id' not in err:return {'ok':False,'error':err}
        try:
            if typ=='gsh-store':
                r=self._build({**cfg,'id':cfg.get('id') or 'test'}).probe()
            elif typ=='localfolder':
                r=self._sample_local_folder(str(cfg.get('path','')))
            elif typ=='itch':
                p=ItchProvider({'id':'test','name':'itch.io','butler_path':cfg.get('butler_path','')},self.home,self.settings_dir);r={'type':'itch',**p.service.status()}
            elif typ=='gog':
                p=GogHeroicProvider({'id':'test','name':'GOG','auth_path':cfg.get('auth_path',''),'gogdl_path':cfg.get('gogdl_path','')},self.home);ok=bool(p.auth_path and p.gogdl_path)
                if ok:p._token()
                r={'ok':ok,'type':'gog','auth_path':p.auth_path,'gogdl_path':p.gogdl_path,'gog_config_path':p.gog_config_path,**({} if ok else {'error':tr('Session Heroic GOG ou gogdl introuvable', 'Heroic GOG session or gogdl not found')})}
            elif typ=='plugin':
                try:p=self._build(cfg);r={'ok':True,'type':'plugin','name':getattr(p,'name',cfg.get('name') or cfg.get('id'))}
                except Exception as e:r={'ok':False,'type':'plugin','error':redact_text(e)}
            elif typ=='flathub':
                doc,net_meta=self._fetch_json('https://flathub.org/api/v2/appstream/org.gimp.GIMP',headers={'User-Agent':'GameDeck/2.2','Accept':'application/json'},timeout=12,max_bytes=2*1024*1024)
                ok=isinstance(doc,dict) and str(doc.get('id') or '')=='org.gimp.GIMP'
                r={'ok':ok,'type':'flathub','count':None,'flatpak':shutil.which('flatpak') or '',**({} if ok else {'error':tr('API Flathub indisponible', 'Flathub API unavailable')})}
            else:
                url=str(cfg.get('url','')).strip()
                if not url.startswith('https://'):return {'ok':False,'error':tr('HTTPS requis', 'HTTPS required'),'type':typ}
                # Same size budget as the runtime refresh (2 GiB), streamed and counted
                #; a GameSourceHub catalog.json is probed through its compact index.
                prefetched=None;counter=ItemCounter()
                if typ=='auto' and not url.lower().startswith(('https://github.com/','https://www.github.com/')):
                    prefetched,net_meta,counter=self._probe_catalog(url)
                    typ=self._detect_remote_doc(url,prefetched)
                elif typ=='auto':typ='github'
                if typ=='romdeck':
                    r={'ok':False,'type':'romdeck','count':counter.count(prefetched,'games') if isinstance(prefetched,dict) else 0,
                       'error':tr('Catalogue ROMDeck détecté : ajouter cette source dans Jeux rétro · ROMDeck, pas dans le Catalogue', 'ROMDeck catalogue detected: add this source in ROMDeck, not in the Catalog')}
                elif typ=='gitea':
                    p=GiteaReleaseProvider({'id':'test','name':'test','url':url});api=f'{p.base}/api/v1/repos/{p.owner}/{p.repo}/releases'
                    doc,net_meta=self._fetch_json(api,headers={'User-Agent':'GameDeck/2.2','Accept':'application/json'},timeout=12,max_bytes=8*1024*1024);r={'ok':isinstance(doc,list),'type':'gitea','count':len(doc) if isinstance(doc,list) else 0}
                elif typ=='github':
                    # Through core/github_releases like the source itself (ETag, the quota's pause, the pages meanwhile)
                    from ..core import github_releases as gh
                    p=GitHubReleaseProvider({'id':'test','name':'test','url':url})
                    try:doc=gh.releases(p.owner,p.repo,10);r={'ok':True,'type':'github','count':len(doc)}
                    except (gh.Offline,PermissionError,ValueError) as exc:r={'ok':False,'type':'github','count':0,'error':gh.said(exc)}
                else:
                    doc=prefetched
                    if doc is None:doc,net_meta,counter=self._probe_catalog(url)
                    if typ=='manifest':
                        count=counter.count(doc,'games' if doc.get('schema')==1 else 'items') if isinstance(doc,dict) else 0
                        ok=isinstance(doc,dict) and ((doc.get('schema')==1 and isinstance(doc.get('games'),list)) or (doc.get('schema') in {'gamesourcehub-manifest-v1','gamesourcehub-index-v1'} and isinstance(doc.get('items'),list)))
                        error=tr('Format Manifest du Catalogue/GameSourceHub non reconnu', 'GameDeck/GameSourceHub Manifest format not recognised')
                    else:
                        if isinstance(doc,list):
                            count=counter.count(doc,None);ok=True
                        elif isinstance(doc,dict):
                            key=next((k for k in ('downloads','games','items') if k in doc),None)
                            value=doc.get(key) if key else None
                            ok=bool(key) and isinstance(value,list);count=counter.count(doc,key) if ok else 0
                        else:
                            count=0;ok=False
                        error=tr('Format Hydra JSON non reconnu (liste ou clé downloads/games/items attendue)', 'Hydra JSON format not recognised (list or downloads/games/items key expected)')
                    r={'ok':ok,'type':typ,'count':count,**({} if ok else {'error':error})}
                    if net_meta.get('probed_url'):r['detail']=tr('Index compact catalog.index.json détecté (utilisé par la synchronisation)', 'Compact catalog.index.json index detected (used by the sync)')
        except Exception as e:r={'ok':False,'error':redact_text(e),'type':typ}
        r['elapsed_ms']=max(0,int((time.monotonic()-started)*1000))
        if net_meta:
            r['transport']=str(net_meta.get('backend') or '')
            r['bytes']=int(net_meta.get('bytes') or 0)
            if net_meta.get('ca_bundle'):r['ca_bundle']=str(net_meta.get('ca_bundle'))
        pid=str(cfg.get('id') or '')
        if pid and pid!='test' and not cfg.get('_ephemeral'):
            self.note_health(pid,ok=bool(r.get('ok')),error=r.get('error',''),count=r.get('count'),event='test')
        return r
