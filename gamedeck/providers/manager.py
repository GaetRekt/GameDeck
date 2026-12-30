import asyncio  # compatibility injection point for variant timing tests/tools
import re
import threading
import time
from pathlib import Path

from ..core.store import JsonStore
from ..core.secure_fetch import fetch_json, fetch_json_large
from ..core.storage import StorageService
from ..core.redaction import redact_text
from .local import LocalProvider
from .manifest import ManifestProvider
from .hydra_compat import HydraCompatProvider
from .gitea import GiteaReleaseProvider
from .github import GitHubReleaseProvider
from .flathub import FlathubProvider
from .local_folder import LocalFolderProvider
from .itch import ItchProvider
from .gog import GogHeroicProvider
from .manager_shared import (
    RESERVED_IDS, SOURCE_HTTP_HEADERS, REMOTE_TYPES, CONFIG_TYPES,
    MAX_IMPORT_BYTES, MAX_IMPORT_PROVIDERS,
)
from .manager_plugins import ProviderPluginMixin
from .manager_probe import ProviderProbeMixin
from .manager_config import ProviderConfigMixin
from .manager_variants import ProviderVariantMixin
from ..core.i18n import tr


class ProviderManager(ProviderVariantMixin, ProviderPluginMixin, ProviderProbeMixin, ProviderConfigMixin):
    # Sources that are always present, before the ones the player adds.
    BUILTIN=(LocalProvider,)
    def __init__(self,settings_dir,home=None,logs=None,user_context=None):
        self.settings_dir=Path(settings_dir);self.home=Path(home or Path.home());self.providers={};self.user=user_context
        self.config_path=self.settings_dir/'providers.json';self.store=JsonStore(self.config_path,[],records=True);self.logs=logs
        self.storage=StorageService(self.home,None,self.user)
        self.health_store=JsonStore(self.settings_dir/'provider-health.json',{})
        self._load_lock=threading.RLock()
        # Short-lived server-side transaction cache for variants already shown in the
        # controller modal.  The final Install/Update click must consume the exact
        # provider-produced object instead of re-fetching a 100+ MiB GameSourceHub
        # catalogue after the modal closes.  Frontend data never populates this cache.
        self._variant_selection_cache={}

    def _rows(self):return [r for r in self.store.load() if isinstance(r,dict)]

    def _health(self):
        d=self.health_store.load();return d if isinstance(d,dict) else {}

    def _build(self,cfg):
        typ=cfg.get('type')
        if typ=='gsh-store':
            from .gsh_store_provider import DiscoveryStoreProvider
            return DiscoveryStoreProvider(cfg,getattr(self,'catalog',None))
        if typ=='manifest':
            provider=ManifestProvider(cfg);provider._gsh_catalog_info=getattr(self,'catalog_info',None)
            return provider
        if typ=='hydra':return HydraCompatProvider(cfg)
        if typ=='gitea':return GiteaReleaseProvider(cfg)
        if typ=='github':return GitHubReleaseProvider(cfg)
        if typ=='flathub':return FlathubProvider(cfg,self.user) if self.user else FlathubProvider(cfg)
        if typ=='localfolder':return LocalFolderProvider(cfg,self.storage)
        if typ=='itch':return ItchProvider(cfg,self.home,self.settings_dir,self.user) if self.user else ItchProvider(cfg,self.home,self.settings_dir)
        if typ=='gog':return GogHeroicProvider(cfg,self.home,self.user) if self.user else GogHeroicProvider(cfg,self.home)
        if typ=='plugin':return self._build_plugin(cfg)

    def load(self):
        # Loading registry plugins imports Python and rebuilds the live provider map.
        # Source edits and cold-start recovery can request a reload concurrently; publish
        # one complete map atomically instead of exposing a half-rebuilt dictionary.
        with self._load_lock:
            loaded={}
            for cls in self.BUILTIN:p=cls();loaded[p.id]=p
            for cfg in self._rows():
                if cfg.get('id') in RESERVED_IDS or cfg.get('id') in loaded:continue
                try:
                    p=self._build(cfg)
                    if p:loaded[p.id]=p
                except Exception as e:
                    self.note_health(str(cfg.get('id') or '?'),ok=False,error=str(e),event='load')
                    if self.logs:self.logs.add('error',f"source {cfg.get('id')}: {e}")
            self.providers=loaded
            # Provider identities/configuration may have changed: never carry a trusted
            # variant object across a registry reload.
            self._variant_selection_cache.clear()

    def describe(self):
        out=[];health=self._health();rows=self._rows();configs={r.get('id'):r for r in rows};seen=set()
        for p in self.providers.values():
            try:d=p.describe()
            except Exception:d={'id':getattr(p,'id','?'),'name':getattr(p,'name','?'),'enabled':getattr(p,'enabled',True)}
            if not d.get('type'):d['type']='builtin'
            cfg=configs.get(d.get('id')) or {}
            # Editable non-secret config fields are exposed so the controller UI can edit in place.
            for k in ('url','resolver_url','path','butler_path','auth_path','gogdl_path','remote','version','capabilities','permissions','tree_sha256','gamedeck_min','gamedeck_max'):
                if k in cfg:d[k]=cfg.get(k)
            d.update(health.get(str(d.get('id')),{}));d['loaded']=True
            refresh = getattr(p, '_search_refresh_diagnostic', None)
            if isinstance(refresh, dict):
                d['refresh_status'] = dict(refresh)
                d['healthy'] = refresh.get('ok') is True
                d['last_error'] = '' if d['healthy'] else refresh.get('message', tr('Actualisation échouée', 'Refresh failed'))
                if refresh.get('cached_snapshot'):d['last_error'] += tr(' Données en cache conservées.', ' Cached data kept.')
            seen.add(str(d.get('id')));out.append(d)
        # Keep broken configured sources visible. Older releases could save a bad row and
        # then drop it from self.providers during load(), making it impossible to edit/remove
        # from Gaming Mode without touching providers.json by hand.
        for cfg in rows:
            pid=str(cfg.get('id') or '')
            if not pid or pid in seen:continue
            d={'id':pid,'name':cfg.get('name') or pid,'enabled':cfg.get('enabled',True),'type':cfg.get('type') or 'unknown','loaded':False}
            for k in ('url','resolver_url','path','butler_path','auth_path','gogdl_path','remote','version','capabilities','permissions','tree_sha256','gamedeck_min','gamedeck_max'):
                if k in cfg:d[k]=cfg.get(k)
            d.update(health.get(pid,{}))
            d['healthy']=False
            d.setdefault('last_error',tr('Source invalide/non chargée : l’ouvrir pour corriger sa configuration', 'Invalid/unloaded source - open it to fix its setup'))
            out.append(d)
        return out

    def note_health(self,pid,*,ok,error='',count=None,event='sync'):
        if not pid or pid in RESERVED_IDS:return
        now=int(time.time())
        def mut(d):
            if not isinstance(d,dict):return
            row=dict(d.get(pid) or {})
            row['healthy']=bool(ok);row['last_error']='' if ok else redact_text(error or 'Unknown error')[:1000]
            row['last_checked_at']=now
            if count is not None:row['last_count']=int(count)
            if event=='sync':row['last_sync_at']=now
            if event=='test':row['last_test_at']=now
            d[pid]=row
        self.health_store.mutate(mut)

    def _save(self,rows):self.store.save(rows);self.load()

    def release_idle_memory(self):
        """Let providers drop expired in-memory snapshots, and the rows of a feed nobody uses (called by the idle pump)."""
        released=0
        for provider in list((getattr(self,'providers',None) or {}).values()):
            for hook in (getattr(provider,'release_idle_snapshot',None),getattr(provider,'release_idle_rows',None)):
                if callable(hook):
                    try:released+=1 if hook() else 0
                    except Exception:pass
        return released

    def _validate_common(self,cfg):
        pid=str(cfg.get('id',''))
        if not re.fullmatch(r'[A-Za-z0-9_.-]{2,64}',pid) or pid in {'.','..'}:return 'Invalid provider id'
        if pid.lower() in RESERVED_IDS:return tr('Identifiant réservé', 'Reserved identifier')
        typ=cfg.get('type','auto')
        if typ!='auto' and typ not in CONFIG_TYPES:return 'Unsupported provider type'

    def itch_login(self,pid,key):
        p=self.providers.get(pid)
        if not isinstance(p,ItchProvider):return {'ok':False,'error':tr('Source itch.io introuvable', 'itch.io source not found')}
        return p.service.login_api_key(key)

    def _fetch_json(self, *args, **kwargs):
        """Resolve secure JSON transport through this module's public injection point."""
        return fetch_json(*args, **kwargs)

    def _fetch_catalog_json(self, *args, **kwargs):
        """Disk-backed bounded fetch for large Hydra/GameSourceHub catalogues."""
        return fetch_json_large(*args, **kwargs)
