import asyncio
import time
from .manifest import ManifestProvider, FullManifestWarming
from .gamesourcehub_download_http import StoreDownloadError
from ..core.gsh_api_diagnostics import operation
from .variant_request import refusal, remaining, drop_cached, recently_silent, remember_silence, forget_silence, stage
from ..core.i18n import tr; from .source_down import SourceDown, reason
class ProviderVariantMixin:
    @staticmethod
    def _variant_cache_key(pid,gid,variant_id):
        return (str(pid or ''),str(gid or ''),str(variant_id or ''))

    def _remember_variants(self,pid,gid,rows,ttl=180.0):
        if not isinstance(rows,list):return rows
        now=time.monotonic();cache=self._variant_selection_cache
        for key,value in list(cache.items()):
            if not isinstance(value,tuple) or len(value)!=2 or float(value[0] or 0)<=now:cache.pop(key,None)
        for row in rows:
            if not isinstance(row,dict) or row.get('_gsh_unit_release'):continue
            variant_id=str(row.get('id') or '').strip()
            if variant_id:cache[self._variant_cache_key(pid,gid,variant_id)]=(now+max(1.0,float(ttl)),dict(row))
        if len(cache)>512:
            for key,_ in sorted(cache.items(),key=lambda kv:float(kv[1][0] or 0))[:len(cache)-512]:cache.pop(key,None)
        return rows
    def cached_variant(self,pid,gid,variant_id):
        key=self._variant_cache_key(pid,gid,variant_id);row=self._variant_selection_cache.get(key)
        if not isinstance(row,tuple) or len(row)!=2:return None
        if float(row[0] or 0)<=time.monotonic():self._variant_selection_cache.pop(key,None);return None
        return dict(row[1]) if isinstance(row[1],dict) else None
    @operation
    async def variants_detailed(self,pid,gid,source_hint=None,force=False,nonblocking=False):
        p=self.providers.get(pid)
        if not p:
            return {'ok':False,'items':[],'code':'provider-missing','error':tr(f'Source {pid or "inconnue"} indisponible', f'Source {pid or "unknown"} unavailable'),'retryable':False}
        t0=time.monotonic();refused=refusal(gid,source_hint)   # A request that cannot name a version, answered at once
        if refused:return refused
        refused=recently_silent(self,pid,gid,force);step='cache'   # Twice without an answer: not a third time within the minute
        if refused:return refused
        try:
            if force and isinstance(p,ManifestProvider) and hasattr(p,'invalidate_variant_cache'):
                await drop_cached(p,gid,t0)
            step=stage(p)
            call=p.variants(gid,source_hint,nonblocking=nonblocking) if isinstance(p,ManifestProvider) else p.variants(gid)
            try:rows=await asyncio.wait_for(call,timeout=remaining(t0))
            except FullManifestWarming as warm:
                return {'ok':False,'items':[],'retryable':True,'elapsed_ms':int((time.monotonic()-t0)*1000),**({'code':'warm-failed','error':warm.error} if warm.error else {'code':'warming','warming':True,'retry_after_ms':warm.retry_after_ms})}
            listed=bool(rows) if isinstance(rows,list) else False
            if listed:
                from ..core.account_links import usable_ways;rows=usable_ways(rows)   # No link that needs the source's account
                if not rows:
                    from ..domains.release_artifacts import remember_none;remember_none(self,pid,gid,'account-only links')
            forget_silence(self,pid,gid)
            rows=self._remember_variants(pid,gid,rows) if isinstance(rows,list) else []
            if rows:
                return {'ok':True,'items':rows,'code':'ok','retryable':False,'elapsed_ms':int((time.monotonic()-t0)*1000)}
            hint=source_hint if isinstance(source_hint,dict) else {}
            schema=str(hint.get('manifest_schema') or '')
            if bool(hint.get('hydra43_uri_groups')):
                error=tr('Aucune méthode Hydra 4.3 complète et compatible n’est disponible pour cette version. Vérifier les parties et les miroirs, ou passer par le catalogue en ligne pour les hébergeurs protégés.', 'No complete and compatible Hydra 4.3 method is available for this version. Check the parts and the mirrors, or go through the online catalog for protected hosts.')
                code='hydra43-no-compatible-method'
            elif getattr(p,'store_only',False):
                error=tr('Aucune méthode automatisable n’est publiée pour cette version du catalogue. Choisir une autre version ou actualiser sa source.', 'No automatable method is published for this Store version. Choose another version or refresh its source.')
                code='gsh-store-no-method'
            elif schema=='gamesourcehub-index-v1':
                error=tr('Version trouvée dans le catalogue en ligne, mais aucune méthode installable n’y a été retrouvée : sa liste n’est peut-être pas à jour, ou la version n’a aucun lien automatisable.', 'Version found in the online catalog, but no installable method was found there: its list may be out of date, or the version holds no automatable link.')
                code='gsh-index-full-miss'
            elif schema=='gamesourcehub-manifest-v1':
                readiness=str(hint.get('download_readiness') or '').upper()
                if readiness in {'INTERACTIVE','BROKEN'}:
                    error=tr('Cette méthode demande une action sur la page de l’hébergeur. Choisir une autre version ou vérifier la source.', 'This method asks for an action on the host’s page. Choose another version or check the source.')
                    code='gsh-not-automatable'
                else:
                    error=tr('Aucune méthode Torrent/Direct automatisable n’est publiée pour cette version.', 'No automatable Torrent/Direct method is published for this version.')
                    code='no-automatable-method'
            else:
                error=tr('Aucune méthode de téléchargement automatisable n’a été retournée par cette source.', 'This source returned no automatable download method.')
                code='no-variants'
            return {'ok':False,'items':[],'code':code,'error':error,'retryable':True,'elapsed_ms':int((time.monotonic()-t0)*1000)}
        except StoreDownloadError as exc:
            return {'ok':False,'items':[],'code':exc.code,'error':str(exc),'retryable':exc.retryable,'refreshRequired':exc.refresh_required,'retry_after_ms':exc.retry_after*1000}
        except asyncio.TimeoutError:
            if self.logs:await asyncio.to_thread(self.logs.add,'warning',f'variants provider {pid}/{gid}: délai interactif dépassé (45s) · étape {step} → {stage(p)}')
            remember_silence(self,pid,gid)
            return {'ok':False,'items':[],'code':'timeout','error':tr('La source n’a pas répondu en 45 s. Vérifier le réseau, puis réessayer.', 'The source did not answer within 45 s. Check the network, then try again.'),'retryable':True,'elapsed_ms':int((time.monotonic()-t0)*1000)}
        except Exception as exc:
            if self.logs:await asyncio.to_thread(self.logs.add,'warning',f'variants provider {pid}/{gid}: {reason(exc)}')
            return {'ok':False,'items':[],'code':'provider-error','error':str(exc) if isinstance(exc,SourceDown) else tr('Impossible de charger les méthodes de cette source. Le détail est disponible dans les journaux du Catalogue.', 'Could not load the methods of this source. The details are in the Catalog logs.'),'retryable':True,'elapsed_ms':int((time.monotonic()-t0)*1000)}
        finally:
            dt=time.monotonic()-t0
            if dt>0.5 and self.logs:
                try:await asyncio.to_thread(self.logs.add,'warning',f'get_variants {pid} lent : {dt:.1f}s (gel possible de l’UI)')
                except Exception:pass
    async def variants(self,pid,gid,source_hint=None):
        result=await self.variants_detailed(pid,gid,source_hint,False)
        return list(result.get('items') or [])
