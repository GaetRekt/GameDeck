import asyncio
from ..core import windows_deps
from ..core.redaction import redact_text
from .installation_media import InstallationMediaMixin
from ..core.i18n import tr


class InstallationLibraryMixin(InstallationMediaMixin):
  async def _uninstall_game(self,game_id,log_history=True,allow_adopted_external=False):
   before=await asyncio.to_thread(self.library.get,game_id) if game_id else None
   from ..core.game_busy import busy_answer;busy=busy_answer(self,before,'de le désinstaller') if before else None  # Says which case it is
   if busy:return busy
   r=await self.installer.uninstall_async(game_id,True) if allow_adopted_external else await self.installer.uninstall_async(game_id)
   if r.get('ok') and game_id:
    from .install_request_guard import note_uninstalled;note_uninstalled(self,(before or {}).get('catalog_id'))  # A request made before does not bring it back
    cid=(before or {}).get('catalog_id')   # Uninstalled by its game id, the catalogue said « installed » still
    if cid and getattr(self,'catalog',None) is not None:
     try:await asyncio.to_thread(self.catalog.mark_uninstalled,cid)
     except Exception as ex:await asyncio.to_thread(self.logs.add,'warning',f'catalogue après désinstallation {cid}: {redact_text(ex)}')
    try:await asyncio.to_thread(self.torrent_pipeline.clear_update_snapshots,game_id)
    except Exception as ex:await asyncio.to_thread(self.logs.add,'warning',f'purge sauvegardes MAJ {game_id}: {redact_text(ex)}')
    from ..core.community_orphans import mark_game_removed
    await asyncio.to_thread(mark_game_removed,self,game_id)
    from ..services.requested_install import after_room_freed;after_room_freed(self)  # An extraction waiting for this room starts
   if log_history and (before or {}).get('trial') is not True:await asyncio.to_thread(self.history.add,'uninstall',status='ok' if r.get('ok') else 'error',catalog_id=(before or {}).get('catalog_id') or '',game_id=game_id or '',title=(before or {}).get('title') or game_id,detail=r.get('error') or 'Désinstallation terminée')
   return r
  async def uninstall_game(self,game_id,log_history=True):
   return await self._uninstall_game(game_id,log_history,False)

  async def uninstall_catalog(self,catalog_id,allow_adopted_external=False):
   e=await asyncio.to_thread(self.catalog.get,catalog_id)
   if not e:return {'ok':False,'error':'Catalog entry not found'}
   gid=e.get('installed_game_id')
   if not gid or not await asyncio.to_thread(self.library.get,gid):await asyncio.to_thread(self.catalog.mark_uninstalled,catalog_id);return {'ok':True,'already':True}  # A row left « installed » by an earlier uninstallation is set right
   managed=await asyncio.to_thread(self.library.get,gid) or {}
   if managed.get('steam_native_link'):return {'ok':False,'error':tr('Jeu Steam natif lié : la désinstallation reste gérée par Steam. Utiliser « Ne plus gérer » pour retirer seulement le lien du Catalogue.', 'Linked native Steam game: uninstalling stays with Steam. Use “Stop managing” to remove only the Catalog link.'),'requires_detach':True,'steam_native':True}
   if managed.get('adopted_external') and not allow_adopted_external:return {'ok':False,'error':tr('Jeu non-Steam adopté : le Catalogue ne supprime pas ses fichiers sans confirmation explicite. Utiliser Détacher pour arrêter la gestion sans toucher au jeu.', 'Adopted non-Steam game: the Catalog does not delete its files without explicit confirmation. Use Detach to stop managing it without touching the game.'),'requires_detach':True}
   r=await self._uninstall_game(gid,False,allow_adopted_external)
   if r.get('ok'):
    fresh=await asyncio.to_thread(self.catalog.mark_uninstalled,catalog_id)
    if fresh:await asyncio.to_thread(self.steam.catalog_stage,fresh,None)
    if managed.get('trial') is not True:await asyncio.to_thread(self.history.add,'uninstall',catalog_id=catalog_id,game_id=gid,title=e.get('title'),detail='Désinstallation terminée')
   else:await asyncio.to_thread(self.history.add,'uninstall',status='error',catalog_id=catalog_id,game_id=gid,title=e.get('title'),detail=r.get('error') or 'Échec')
   return r

  def catalog_shortcut_payload(self,catalog_id):
   e=self.catalog.get(catalog_id)
   if not e:return {'ok':False,'error':'Catalog entry not found'}
   g=self.library.get(e.get('installed_game_id')) if e.get('installed_game_id') else None
   if g and g.get('steam_native_link'):
    return {'ok':True,'native_store':True,'steam_native_link':True,'store_appid':int(g.get('store_appid') or g.get('steam_appid') or 0),'steam_appid':int(g.get('steam_appid') or 0),'installed':True}
   return self.steam.catalog_payload(e,g)

  def catalog_shortcut_payloads(self,catalog_ids):
   ids=[str(x or '').strip() for x in (catalog_ids or []) if str(x or '').strip()][:128];out={}
   for cid in ids:
    try:out[cid]=self.catalog_shortcut_payload(cid)
    except Exception as ex:out[cid]={'ok':False,'error':redact_text(ex)}
   return {'ok':True,'payloads':out,'count':len(out)}

  def launch_catalog(self,catalog_id,force=False):
   # What « Jouer » answers is said in plain words, in Steam's language — « Game not installed » came
   # back in raw English on a French console
   e=self.catalog.get(catalog_id)
   if not e:return {'ok':False,'error':tr('Ce jeu n’est plus dans le Catalogue.', 'This game is no longer in the Catalog.')}
   if not e.get('installed_game_id'):return {'ok':False,'error':tr('Ce jeu n’est pas installé.', 'This game is not installed.')}
   if int(e.get('launch_failures') or 0)>=3 and not force:return {'ok':False,'error':tr('Ce jeu n’a pas démarré les trois dernières fois. Lisez le journal, puis choisissez « Forcer le lancement » dans ses options.', 'This game did not start the last three times. Read the log, then choose “Force launch” in its options.'),'circuit_breaker':True}
   g=self.library.get(e['installed_game_id'])
   if not g:return {'ok':False,'error':tr('Le jeu n’est plus dans la bibliothèque du Catalogue : réinstallez-le ou réparez l’installation.', 'The game is no longer in the Catalog’s library: install it again or repair the install.')}
   if g.get('steam_native_link') or g.get('launch_backend')=='steam-native':
    return {'ok':False,'requires_steam':True,'steam_appid':int(g.get('steam_appid') or 0),'steam_native':True,'error':tr('Jeu Steam natif lié : utiliser le bouton Jouer de Steam', 'Linked native Steam game: use Steam’s Play button')}
   if g.get('adopted_shortcut') or g.get('launch_backend')=='steam-shortcut':
    return {'ok':False,'requires_steam':True,'steam_appid':int(g.get('steam_appid') or 0),'error':tr('Jeu adopté : lancer par le raccourci Steam', 'Adopted game: use the Steam shortcut to launch it')}
   try:
    from ..core.linuxrulez_steam_recipe import detect_linuxrulez_steam_recipe
    steam_recipe=detect_linuxrulez_steam_recipe(g)
   except Exception:steam_recipe={'detected':False}
   if steam_recipe.get('detected'):
    return {'ok':False,'requires_steam':True,'steam_appid':int(g.get('steam_appid') or 0),
            'steam_recipe':True,'error':tr('Ce build LinuxRuleZ doit être lancé par Steam pour appliquer son loader, ses options et Proton.', 'This LinuxRuleZ build must be started by Steam to apply its loader, its options and Proton.')}
   if g.get('launch_modes') is not None:
    return {'ok':False,'requires_steam':True,'steam_appid':int(g.get('steam_appid') or 0),'error':tr('Utiliser le raccourci Steam pour choisir le mode de lancement.', 'Use the Steam shortcut to choose the launch mode.')}
   from ..core import launch_prerequisites as later   # components first, in the background, then the game
   if later.preparing(catalog_id):return later.start_after_prerequisites(self,catalog_id,g)
   if self.settings.get().get('windows_deps_auto',True) and g.get('runner') in windows_deps.WINDOWS_RUNNERS:
    try:
     if self.catalog_windows_deps(catalog_id).get('pending'):return later.start_after_prerequisites(self,catalog_id,g)
    except Exception as ex:self.logs.add('warning',f'prérequis Windows {catalog_id}: {redact_text(ex)}')
   r=self.launcher.launch(g);later.record(self,catalog_id,r);return r
