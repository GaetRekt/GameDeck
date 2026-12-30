from ..providers.gsh_release_context import selected_variant
from ..providers.gsh_selection_confirmation import confirmed_source
import asyncio
from pathlib import Path
from ..core.versioning import compare_versions, newest_source
from .installation_resolved import is_resolved_variant
from ..core.update_origin import installed_channel, known_channel, source_confirmation, update_sources
from .update_release import identified_release
from ..core.game_busy import busy_answer
from ..core.i18n import tr


class UpdateDomain:

  async def update_catalog(self,catalog_id,provider='',source_id='',options=None):
   entry=await asyncio.to_thread(self.catalog.reconcile,catalog_id)
   if not entry:return {'ok':False,'error':'Catalog entry not found'}
   if not entry.get('installed') or not entry.get('installed_game_id'):return {'ok':False,'error':tr('Le jeu doit être installé avant une mise à jour', 'The game must be installed before an update')}
   src=None;explicit=bool(provider or source_id)
   if explicit:
    src=self._cached_release_choice(catalog_id,provider,source_id) if provider and source_id and hasattr(self,'_cached_release_choice') else None
    if not src:src=await asyncio.to_thread(self.catalog.choose_source,catalog_id,provider or None,source_id or None)
    # choose_source historically falls back to the first row of a provider when an
    # exact source id is absent. That is useful for legacy install flows but unsafe
    # after the live release picker selected a newer row not in catalog.json yet.
    # With an explicit provider+source id, accept only the exact id (or declared alias).
    if src and provider and source_id:
     aliases={str(a) for a in (src.get('alias_source_ids') or [])}
     if str(src.get('provider') or '')!=str(provider) or (str(src.get('id') or '')!=str(source_id) and str(source_id) not in aliases):src=None
    if src and not self._release_matches_entry(entry,src):src=None
    # The release picker can use a live provider result newer than persisted
    # catalog.json. Resolve that exact provider/id instead of silently falling back
    # to the one stale source stored in the catalogue.
    if not src and provider and source_id:
     # Keep the user's exact backend-produced choice transactional. The normal chooser
     # cache is only 20 s for freshness, but the final confirm must not restart a slow
     # provider sweep merely because the user spent a little longer on confirmation.
     if hasattr(self,'_cached_release_choice'):
      cached=self._cached_release_choice(catalog_id,provider,source_id)
      if cached and self._release_matches_entry(entry,cached):src=cached
     if not src:
      choices=await self.catalog_release_choices(catalog_id)
      src=next((s for s in (choices.get('items') or []) if str(s.get('provider') or '')==str(provider) and str(s.get('id') or '')==str(source_id) and self._release_matches_entry(entry,s)),None)
    if not src:
     await asyncio.to_thread(self.logs.add,'warning',f'update selection rejected: target={entry.get("title")!r} provider={provider!r} source_id={source_id!r}')
     return {'ok':False,'error':tr('La version sélectionnée ne correspond plus à ce jeu. Actualiser les versions avant de réessayer.', 'The selected version no longer matches this game. Refresh the versions before trying again.'),'selection_rejected':True}
   else:
    channel=installed_channel(entry)
    if not known_channel(channel):return {'ok':False,'source_unknown':True,'error':tr('Source précédente inconnue : choisir explicitement une version avant la mise à jour', 'Previous source unknown: choose a version explicitly before the update')}
    if channel:
     candidates=[s for s in update_sources(entry,channel) if self._release_matches_entry(entry,s)]
     src=newest_source(candidates,str(entry.get('installed_version') or ''))
     if src and channel.get('source_identity') is not None and src.get('source_identity') is None:
      # Listed by the catalogue without its source identity: read again from its source, it must carry the game's.
      src=await identified_release(self,catalog_id,entry,src,channel)
      if not src:return {'ok':False,'retryable':True,'error':tr('La version plus récente n’a pas pu être confirmée auprès de sa source. Réessayer plus tard, ou choisir la version dans la fiche.', 'The newer version could not be confirmed with its source. Try again later, or choose the version on the game page.')}
     if not src:
      label=str(channel.get('label') or channel.get('origin_source') or channel.get('source_family') or channel.get('provider') or tr('source mémorisée', 'remembered source'))
      await asyncio.to_thread(self.logs.add,'info',f'auto update ignorée: catalog={catalog_id!r} canal={label!r} aucune version plus récente')
      return {'ok':False,'channel_no_update':True,'channel':channel,'error':tr(f'Aucune version plus récente dans le canal « {label} »', f'No newer version in the “{label}” channel')}
    else:
     src=await asyncio.to_thread(self.catalog.update_source,catalog_id)
     if src and not self._release_matches_entry(entry,src):src=None
   if not src:return {'ok':False,'error':tr('Aucune version plus récente compatible détectée', 'No newer compatible version detected')}
   src,context_error=await confirmed_source(self,entry,src,provider,source_id,options)
   if context_error:return context_error
   options=options if isinstance(options,dict) else {}
   if explicit and not options.get('allow_source_change'):
    confirmation=source_confirmation(entry,src)
    if confirmation:return confirmation
   installed_version=str(entry.get('installed_version') or '').strip()
   selected_version=str(src.get('version') or '').strip()
   if explicit and not installed_version and not options.get('allow_unknown_local'):
    return {'ok':False,'error':tr(f'La version installée est inconnue : le Catalogue ne peut pas dire si {selected_version or "celle-ci"} est plus récente. Ses fichiers remplaceront ceux du jeu.', f'The installed version is unknown: the Catalog can’t tell whether {selected_version or "this one"} is newer. Its files will replace the game’s.'),'requires_confirmation':'unknown_local','selected_version':selected_version}
   if explicit and installed_version:
    comparison=compare_versions(selected_version,installed_version)
    if comparison is None and not options.get('allow_non_newer'):
     return {'ok':False,'error':tr('Versions impossibles à comparer : confirmation requise', 'Versions cannot be compared: confirmation required'),'requires_confirmation':'uncomparable','selected_version':selected_version,'installed_version':installed_version}
    if comparison is not None and comparison<=0 and not options.get('allow_non_newer'):
     return {'ok':False,'error':tr('La version sélectionnée n’est pas plus récente : confirmation requise', 'The selected version is not newer: confirmation required'),'requires_confirmation':'non_newer','comparison':comparison,'selected_version':selected_version,'installed_version':installed_version}
   game=await asyncio.to_thread(self.library.get,entry.get('installed_game_id'))
   if not game:return {'ok':False,'error':tr('Entrée installée introuvable', 'Installed entry not found')}
   from .update_platform_guard import platform_refusal
   refused=await platform_refusal(self,catalog_id,entry,src,game)  # Before anything is resolved or downloaded.
   if refused:return refused
   busy=busy_answer(self,game,'d’appliquer une mise à jour')
   if busy:return busy
   target=str(game.get('install_dir') or '')
   if not target:return {'ok':False,'error':tr('Dossier d’installation inconnu : mise à jour automatique impossible', 'Install folder unknown: automatic update impossible')}
   adopted_external=bool((game.get('adopted_shortcut') and game.get('adopted_external')) or game.get('steam_native_link'))
   if adopted_external and not game.get('steam_native_link'):
    # Legacy adopted rows can predate newer wrapper/root guards. Refuse *before* the
    # download so a shared launcher (OnlineFix Linux Launcher, etc.) is never used as
    # the destination of a full-game overlay.
    from ..core.steam_native import unsafe_install_root, is_launcher_executable
    try:
     root=Path(target).expanduser();exe=Path(str(game.get('executable') or '')).expanduser()
     why=unsafe_install_root(root,self.home)
     wrapper=bool(str(game.get('executable') or '').strip() and is_launcher_executable(exe))
    except Exception:
     why=tr('dossier adopté invalide', 'invalid adopted folder');wrapper=True
    if why or wrapper:
     detail=why or tr(f'lanceur partagé ({exe.name})', f'shared launcher ({exe.name})')
     await asyncio.to_thread(self.logs.add,'warning',f"update blocked unsafe adopted target: game={entry.get('title')!r} target={target!r} reason={detail}")
     return {'ok':False,'error':tr(f'Mise à jour automatique bloquée : le raccourci adopté pointe vers un {detail}, pas vers le dossier propre du jeu. Détacher/réassocier le jeu ou définir un vrai dossier de jeu avant de mettre à jour.', f'Automatic update blocked: the adopted shortcut points to a {detail}, not to the game’s own folder. Detach/re-link the game or set a real game folder before updating.'),'unsafe_external_target':True}
   if options.get('automatic') is True and not explicit and adopted_external:
    from ..core.adopted_update import offered_only
    refused=await asyncio.to_thread(offered_only,self.torrent_pipeline,game)   # Its packages go beside the file Steam launches
    if refused:return refused
   settings=await asyncio.to_thread(self.settings.get)
   if not settings.get('update_overwrite',True):return {'ok':False,'error':tr('Écrasement des fichiers désactivé dans Paramètres > Mises à jour', 'File overwrite disabled in Settings > Updates')}
   extras_cfg=await asyncio.to_thread(self.extras.config,catalog_id)
   extra={'auto_install_requested':options.get('download_only') is not True,'download_only':options.get('download_only') is True,'catalog_id':catalog_id,'catalog_provider':src.get('provider'),'catalog_source_id':src.get('id'),'_expected_source_identity':src.get('source_identity'),'dlcs':extras_cfg.get('dlcs',[]),
          'update_mode':True,'update_target_game_id':game.get('id'),'update_target_dir':target,'update_from_version':entry.get('installed_version'),
          'adopted_external_update':adopted_external,
          # Started by the catalogue's synchronisation: applied with a copy of the current version (torrent_update_overlay)
          **({'automatic_update':True} if options.get('automatic') is True and not explicit else {})}
   install_gid=src['id'];selected=None
   variant_id=str(options.get('variant_id') or '').strip()
   if variant_id:
    if len(variant_id)>512:return {'ok':False,'error':tr('Variante invalide', 'Invalid variant')}
    selected,selection_error=await selected_variant(self.providers,src,variant_id)
    if selection_error:return selection_error
    if not selected:return {'ok':False,'error':tr('Variante de téléchargement inconnue ou périmée', 'Download variant unknown or out of date')}
    has_title=any(str(selected.get(k) or '').strip() for k in ('source_title','title','identity_title','canonical_title'))
    if has_title and not self._release_matches_entry(entry,selected):
     return {'ok':False,'error':tr('La méthode sélectionnée ne correspond plus à ce jeu. Actualiser les versions avant de réessayer.', 'The selected method no longer matches this game. Refresh the versions before trying again.'),'selection_rejected':True}
    install_gid=variant_id;extra['catalog_variant_id']=variant_id
   resolved=selected if is_resolved_variant(selected) else None
   result=(await self._install_resolved(src['provider'],install_gid,resolved,extra) if resolved and hasattr(self,'_install_resolved') else await self.install(src['provider'],install_gid,extra,**({'source_hint':src} if src.get('_gsh_list_context') and not variant_id else {})))
   if result.get('ok'):
    result['update']=True;result['from_version']=entry.get('installed_version');result['to_version']=src.get('version')
    # An explicit manual choice intentionally changes the update channel. Automatic
    # updates stay pinned to the remembered source family (LinuxRuleZ, SteamRIP, ...).
    if explicit:
     try:await asyncio.to_thread(self.extras.remember_update_channel,catalog_id,src)
     except Exception as ex:await asyncio.to_thread(self.logs.add,'warning',f'canal de mise à jour non mémorisé pour {catalog_id}: {ex}')
    channel=await asyncio.to_thread(self.extras.config,catalog_id)
    result['update_channel']=(channel or {}).get('update_channel') or {}
   await asyncio.to_thread(self.history.add,'update',status='queued' if result.get('queued') else ('ok' if result.get('ok') else 'error'),catalog_id=catalog_id,game_id=game.get('id'),title=entry.get('title'),provider=src.get('provider'),detail=result.get('error') or f"{entry.get('installed_version') or '?'} → {src.get('version') or '?'}")
   return result

  def catalog_updates(self):
   # Every installed game names its catalogue entry: the summary reads those rows alone. One that does not (a library
   # older than that field) keeps the complete scan.
   rows=self.library.list() or [];ids=[g.get('catalog_id') for g in rows if isinstance(g,dict)]
   return self.catalog.updates(ids if all(ids) else None)

  def catalog_update_history(self,catalog_id):
   e=self.catalog.get(catalog_id) or {};gid=e.get('installed_game_id') or ''
   return {'ok':True,'items':self.torrent_pipeline.update_history_for(gid,catalog_id),'manifests':self.torrent_pipeline.update_manifests_for(gid) if gid else []}

  def catalog_update_backups(self,catalog_id):
   e=self.catalog.get(catalog_id) or {};gid=e.get('installed_game_id') or ''
   enabled=bool(self.settings.get().get('update_backup'))
   history=self.torrent_pipeline.update_history_for(gid,catalog_id) if (gid or catalog_id) else []
   if not gid:return {'ok':True,'enabled':enabled,'items':[],'history':history,'manifests':[]}
   return {'ok':True,'enabled':enabled,'items':self.torrent_pipeline.update_snapshots_for(gid),'history':history,'manifests':self.torrent_pipeline.update_manifests_for(gid)}

  async def rollback_catalog_update(self,catalog_id):
   e=await asyncio.to_thread(self.catalog.get,catalog_id) or {};gid=e.get('installed_game_id') or ''
   if not gid:return {'ok':False,'error':tr('Jeu installé introuvable', 'Installed game not found')}
   game=await asyncio.to_thread(self.library.get,gid) or {}
   busy=busy_answer(self,game,'de restaurer une mise à jour')
   if busy:return busy
   r=await asyncio.to_thread(self.torrent_pipeline.rollback_update,gid)
   if r.get('ok'):
    game=r.get('game') or {};await asyncio.to_thread(self.catalog.mark_installed,catalog_id,game)
   await asyncio.to_thread(self.history.add,'update-rollback',status='ok' if r.get('ok') else 'error',catalog_id=catalog_id,game_id=gid,title=e.get('title'),detail=r.get('error') or 'Rollback de mise à jour terminé')
   return r


  async def reset_catalog_update_marker(self,catalog_id):
   e=await asyncio.to_thread(self.catalog.get,catalog_id) or {};gid=e.get('installed_game_id') or ''
   if not gid:return {'ok':False,'error':tr('Jeu installé introuvable', 'Installed game not found')}
   game=await asyncio.to_thread(self.library.get,gid) or {}
   busy=busy_answer(self,game,'de corriger l’état de mise à jour')
   if busy:return busy
   snaps=await asyncio.to_thread(self.torrent_pipeline.update_snapshots_for,gid)
   if snaps:
    return {'ok':False,'error':tr('Une sauvegarde rollback existe : utiliser « Restaurer la version précédente » pour restaurer aussi les fichiers.', 'A rollback backup exists: use “Restore the previous version” to restore the files too.'),'snapshot_available':True}
   history=await asyncio.to_thread(self.torrent_pipeline.update_history_for,gid,catalog_id)
   last=next((x for x in history if x.get('action')=='update'),None)
   if not last:return {'ok':False,'error':tr('Aucune mise à jour précédente trouvée pour corriger la version déclarée', 'No previous update found to fix the declared version')}
   previous=str(last.get('from_version') or '').strip()
   if not previous:return {'ok':False,'error':tr('La version précédente est inconnue : correction automatique impossible', 'The previous version is unknown: automatic fix impossible')}
   current=str(game.get('version') or e.get('installed_version') or '').strip()
   r=await asyncio.to_thread(self.library.merge,gid,{'version':previous})
   if not r.get('ok'):return r
   restored=r.get('game') or game
   await asyncio.to_thread(self.catalog.mark_installed,catalog_id,restored)
   await asyncio.to_thread(self.logs.add,'warning',f'update marker reset: catalog={catalog_id!r} game={gid!r} {current or "?"} -> {previous} (fichiers inchangés)')
   await asyncio.to_thread(self.history.add,'update-marker-reset',status='ok',catalog_id=catalog_id,game_id=gid,title=e.get('title'),detail=f'{current or "?"} → {previous} · fichiers inchangés')
   return {'ok':True,'game':restored,'from_version':current,'to_version':previous,'files_unchanged':True}

  def update_safety_status(self):return self.torrent_pipeline.update_safety_status()

  def clear_update_backups(self,catalog_id=''):
   gid=''
   if catalog_id:
    e=self.catalog.get(catalog_id) or {};gid=e.get('installed_game_id') or ''
    # An unknown/uninstalled entry used to fall through to gid='' = purge EVERY game's backups.
    if not gid:return {'ok':True,'removed':0}
   return self.torrent_pipeline.clear_update_snapshots(gid)
