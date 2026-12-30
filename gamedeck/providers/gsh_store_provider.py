"""Per-game Store provider: unit contracts only, never a global manifest fallback."""
import asyncio
from urllib.parse import urlsplit
from .manifest import ManifestProvider
from .gamesourcehub_downloads import unit_variants, unit_resolve
from .gamesourcehub_download_http import fetch_release, StoreDownloadError
from .gsh_store_refresh import selected_rows, refresh_selected
from ..core.i18n import tr

class DiscoveryStoreProvider(ManifestProvider):
    store_only = True

    def __init__(self, config, catalog=None):
        super().__init__(config)
        url=urlsplit(self.url)
        if len(self.url)>2048 or any(ord(c)<=32 or ord(c)==127 for c in self.url):raise ValueError(tr('Adresse du catalogue en ligne invalide', 'Invalid online catalog address'))
        if not self.url.endswith('/api/discovery/bootstrap') or url.scheme!='https' or not url.hostname or url.username is not None or url.password is not None or url.query or url.fragment:
            raise ValueError(tr('Adresse du catalogue en ligne invalide', 'Invalid online catalog address'))
        self.catalog=catalog;self._checked_canonical_ids=set();self._schema='gamesourcehub-index-v1'
        self._meta={'discovery_service':{'base_url':self.url[:-len('/bootstrap')]}}

    def describe(self):
        return {**super().describe(),'type':'gsh-store','store_only':True}

    def probe(self):
        caps=fetch_release(self.url[:-len('/api/discovery/bootstrap')]+'/api/discovery/capabilities',operation='discovery.store_probe')
        ok=isinstance(caps,dict) and caps.get('supportsCatalogFreeInstall') is True and caps.get('releaseListContractVersion')==1 and caps.get('sourceIdentityContractVersion')==1
        return {'ok':ok,'type':'gsh-store','count':None,'detail':tr('Jeux sélectionnés uniquement · aucun catalogue global', 'Selected games only · no global catalogue'),**({} if ok else {'error':tr('Contrat Store à la demande indisponible', 'On-demand Store contract unavailable')})}

    def _stale(self):return False
    async def refresh(self, progress=None):
        await asyncio.to_thread(refresh_selected,self,progress)

    async def search(self, query, progress=None):
        with self._row_cache_lock:rows=self._normalized_rows
        if rows is None:rows=await asyncio.to_thread(selected_rows,self)
        needle=str(query or '').casefold().strip()
        return [row for row in rows if needle in str(row.get('title') or '').casefold()]

    async def variants(self, gid, source_hint=None, nonblocking=False):
        if not self.enabled:raise StoreDownloadError(tr('Source Store désactivée', 'Store source disabled'),retryable=False)
        rows=await unit_variants(self,gid,source_hint)
        return rows if rows is not None else []

    async def resolve(self, gid, source_hint=None):
        if not self.enabled:raise StoreDownloadError(tr('Source Store désactivée', 'Store source disabled'),retryable=False)
        handled,row=await unit_resolve(self,gid,source_hint)
        return row if handled else None

    def _fetch(self,*args,**kwargs):raise RuntimeError(tr('Ce Store ne charge pas de catalogue complet', 'This Store does not load a full catalogue'))
    def _fetch_url(self,*args,**kwargs):raise RuntimeError(tr('Ce Store ne charge pas de catalogue complet', 'This Store does not load a full catalogue'))
