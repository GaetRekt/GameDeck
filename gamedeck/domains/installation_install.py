from ..providers.gsh_release_context import selected_variant; from ..core.i18n import tr
from ..providers.gsh_selection_confirmation import confirmed_source
import asyncio
from ..core.safety import validate_install_root
from .installation_content import fresh_install_source
from ..core.redaction import redact_text;from ..core.catalog_source_holder import entry_for_request
from .installation_resolved import install_resolved, is_resolved_variant
from ..core.gsh_api_diagnostics import operation
from .release_still_published import still_published
from ..core.install_request_outcome import logged

class InstallationInstallMixin:
  async def _install_resolved(self,provider,gid,item,extra=None):
   return await install_resolved(self,provider,gid,item,extra)

  @operation
  async def install(self,provider,gid,extra=None,source_hint=None):
   p=self.providers.providers.get(provider)
   if not p:return {'ok':False,'error':'Unknown provider'}
   # `source_hint`, the live release asked for: without it the provider rereads its whole catalogue (130 s) and loses the release's source identity.
   try:item=await (p.resolve(gid,source_hint=source_hint) if source_hint is not None else p.resolve(gid))
   except Exception as e:
    from ..providers.source_down import reason;await asyncio.to_thread(self.logs.add,'error',redact_text(reason(e)));return {'ok':False,'error':redact_text(e)}
   return await install_resolved(self,provider,gid,item,extra)
  @operation
  async def install_catalog(self,catalog_id,provider='',source_id='',options=None):
   options=options if isinstance(options,dict) else {};variant_id=str(options.get('variant_id') or '').strip()
   if getattr(self,'logs',None):await asyncio.to_thread(self.logs.add,'info',f'install catalog request: catalog={catalog_id!r} provider={provider!r} source={source_id!r} variant={bool(variant_id)}')
   return await logged(self,catalog_id,lambda:InstallationInstallMixin._install_catalog_request(self,catalog_id,provider,source_id,options,variant_id))  # Its outcome too
  async def _install_catalog_request(self,catalog_id,provider,source_id,options,variant_id):
   entry,catalog_id,provider,source_id=await asyncio.to_thread(entry_for_request,self.catalog,catalog_id,provider,source_id)  # The game holding the release
   if not entry:return {'ok':False,'error':tr('Ce jeu n’est plus dans le catalogue local : relancer la recherche, puis réessayer.','This game is no longer in the local catalogue: search again, then retry.'),'catalog_entry_missing':True}  # A result of an earlier search
   src=self._cached_release_choice(catalog_id,provider,source_id) if provider and source_id and hasattr(self,'_cached_release_choice') else None
   if not src:src=await asyncio.to_thread(self.catalog.choose_source,catalog_id,provider or None,source_id or None)
   # A controller release picker can return a provider row newer than catalog.json.
   # choose_source() intentionally has a legacy provider fallback, but with an explicit
   # provider+source id that fallback would silently install the wrong persisted release.
   if src and provider and source_id:
    aliases={str(a) for a in (src.get('alias_source_ids') or [])}
    if str(src.get('provider') or '')!=str(provider) or (str(src.get('id') or '')!=str(source_id) and str(source_id) not in aliases):src=None
    if src and hasattr(self,'_release_matches_entry') and not self._release_matches_entry(entry,src):src=None
   if not src and provider and source_id:
    # Preserve the exact identity selected by the live release picker; never fall back
    # to another persisted release merely because provider names match.
    # The exact release has already been produced by the backend chooser. Reuse it for
    # the short controller transaction before starting another network/provider sweep.
    if hasattr(self,'_cached_release_choice'):src=self._cached_release_choice(catalog_id,provider,source_id)
    if not src and hasattr(self,'catalog_release_choices'):
     choices=await self.catalog_release_choices(catalog_id)
     src=next((s for s in (choices.get('items') or []) if str(s.get('provider') or '')==str(provider) and str(s.get('id') or '')==str(source_id)),None)
   if not src:return {'ok':False,'error':'No installable source'}
   src,context_error=await confirmed_source(self,entry,src,provider,source_id,options)
   if context_error:return context_error
   src,gone=await still_published(self,catalog_id,src,bool(variant_id));source_id=str(src.get('id') or '') if src and source_id else source_id
   if gone:return gone  # A release the source no longer publishes (release_still_published.py)
   if hasattr(self,'_release_matches_entry') and not self._release_matches_entry(entry,src):
    return {'ok':False,'error':tr('La version sélectionnée ne correspond plus à ce jeu. Actualiser les versions avant de réessayer.', 'The selected version no longer matches this game. Refresh the versions before trying again.'),'selection_rejected':True}
   src=fresh_install_source(entry,src,provider,source_id);steam_appid=entry.get('steam_appid');cfg=await asyncio.to_thread(self.extras.config,catalog_id)
   extra={'install_title':str(entry.get('title') or '')[:200],'auto_install_requested':options.get('download_only') is not True,'download_only':options.get('download_only') is True,'catalog_id':catalog_id,'catalog_provider':src.get('provider'),'catalog_source_id':src.get('id'),'_expected_source_identity':src.get('source_identity'),'dlcs':cfg.get('dlcs',[]),**({'trial':True} if options.get('trial') is True else {})}
   install_gid=src.get('id');selected=None
   if variant_id:
    if len(variant_id)>512:return {'ok':False,'error':tr('Variante invalide', 'Invalid variant')}
    selected,selection_error=await selected_variant(self.providers,src,variant_id)
    if selection_error:return selection_error
    if not selected:return {'ok':False,'error':tr('Variante de téléchargement inconnue ou périmée', 'Download variant unknown or out of date')}
    from .install_over_installed import package_refusal;refused=package_refusal(self,entry,src,selected)
    if refused:return refused  # package_requires_existing_game, already_installed
    has_title=any(str(selected.get(k) or '').strip() for k in ('source_title','title','identity_title','canonical_title'))
    if has_title and hasattr(self,'_release_matches_entry') and not self._release_matches_entry(entry,selected):
     return {'ok':False,'error':tr('La méthode sélectionnée ne correspond plus à ce jeu. Actualiser les versions avant de réessayer.', 'The selected method no longer matches this game. Refresh the versions before trying again.'),'selection_rejected':True}
    install_gid=variant_id;extra['catalog_variant_id']=variant_id
   root=str(options.get('install_root') or '').strip();extra.update({'folder_choice':options['folder_choice']} if str(options.get('folder_choice') or '').startswith(('replace:','new:')) and len(str(options['folder_choice']))<=100 else {})  # Only the folder shown
   if root:
    err=validate_install_root(root,self.home)
    if err:return {'ok':False,'error':tr(f'Emplacement d’installation refusé : {err}', f'Install location refused: {err}')}
    extra['install_root']=root
   # Critical transaction guarantee: if the controller already selected a
   # backend-resolved variant, do not call provider.resolve() a second time after the
   # modal closed. This is what made an earlier version appear to ignore the final Install click.
   resolved=selected if is_resolved_variant(selected) else None
   result=(await self._install_resolved(src['provider'],install_gid,resolved,extra) if resolved and hasattr(self,'_install_resolved') else await self.install(src['provider'],install_gid,extra,**({'source_hint':src} if src.get('_gsh_list_context') and not variant_id else {})))
   if result.get('ok') and hasattr(self.extras,'remember_update_channel'):
    try:await asyncio.to_thread(self.extras.remember_update_channel,catalog_id,src)
    except Exception as ex:
     if getattr(self,'logs',None):await asyncio.to_thread(self.logs.add,'warning',f'canal de mise à jour non mémorisé pour {catalog_id}: {redact_text(ex)}')
   if result.get('ok') and not result.get('queued'):
    game=result.get('game') or {}
    if steam_appid:
     await asyncio.to_thread(self.library.merge,game.get('id'),{'steam_appid':steam_appid,'catalog_id':catalog_id,'catalog_provider':src.get('provider'),'catalog_source_id':src.get('id')})
     game=await asyncio.to_thread(self.library.get,game.get('id')) or game;result['game']=game
    await asyncio.to_thread(self.catalog.mark_installed,catalog_id,game)
   if options.get('trial') is not True:await asyncio.to_thread(self.history.add,'install',status='queued' if result.get('queued') else ('ok' if result.get('ok') else 'error'),catalog_id=catalog_id,game_id=(result.get('game') or {}).get('id'),title=entry.get('title'),provider=src.get('provider'),detail=result.get('error') or ('Téléchargement en file' if result.get('queued') else 'Installation terminée'))
   return result
