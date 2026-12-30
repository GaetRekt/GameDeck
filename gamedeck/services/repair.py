import asyncio
from pathlib import Path
from ..core.i18n import tr


async def repair_catalog(self,catalog_id):
 """One repair per game at a time: a second press during a long one started a second reinstall over the same folder."""
 running=self.__dict__.setdefault('_repairs_running',set())
 if catalog_id in running:return {'ok':False,'busy':True,'error':tr('Une réparation de ce jeu est déjà en cours', 'A repair of this game is already running')}
 running.add(catalog_id)
 try:return await _repair(self,catalog_id)
 finally:running.discard(catalog_id)


async def _repair(self,catalog_id):
 v=await self.verify_catalog(catalog_id)
 if not v.get('installed'):return v
 entry=await asyncio.to_thread(self.catalog.reconcile,catalog_id) or {};game=await asyncio.to_thread(self.library.get,v.get('game_id')) or v.get('game') or {}
 if game.get('steam_native_link'):
  return {'ok':bool(v.get('ok')),'repaired':False,'requires_steam_repair':not bool(v.get('ok')),'verify':v,'game':game,
          **({'message':tr('Installation Steam native saine · aucune réécriture du Catalogue nécessaire', 'Healthy native Steam install · no Catalog rewrite needed')} if v.get('ok') else {'error':tr('Installation Steam native à réparer depuis Steam > Propriétés > Fichiers installés > Vérifier l’intégrité', 'Native Steam install to repair from Steam > Properties > Installed Files > Verify integrity')})}
 # Repairing rewrites the launchers, relinks the program or lays files over the folder: never under a running game.
 from ..core.game_busy import busy_answer
 busy=await asyncio.to_thread(busy_answer,self,game,'de le réparer')
 if busy:return {**busy,'verify':v}
 if v.get('ok'):
  await asyncio.to_thread(self.restage,game);await asyncio.to_thread(self.steam.catalog_stage,entry,game)
  return {'ok':True,'repaired':False,'restaged':True,'message':tr('Installation saine · lanceurs Steam régénérés', 'Healthy install · Steam launchers rebuilt'),'verify':v,'game':game}
 failed={str(c.get('id')) for c in (v.get('checks') or []) if not c.get('ok')}
 # An unplugged library is not a corrupt installation. Never 'repair' it by
 # reinstalling somewhere else or by scanning a stale /mnt directory on the root FS.
 if 'storage' in failed:
  return {'ok':False,'error':tr('Volume de stockage externe indisponible : reconnecter le disque, puis relancer la vérification', 'External storage drive unavailable: reconnect the drive, then run the check again'),'verify':v,'needs_storage':True}
 # Runtime repair comes before game-file repair: redownloading a healthy game cannot
 # fix a removed Proton/Wine/UMU binary. Rebind when a safe fallback exists.
 runner=str(game.get('runner') or 'native')
 if 'runner_tool' in failed or 'compat_tool' in failed:
  if runner=='proton':
   d=self.compat.default()
   if not d:return {'ok':False,'error':tr('Aucun Proton fonctionnel détecté : installer/activer Proton avant de réparer le jeu', 'No working Proton detected: install/enable Proton before repairing the game'),'verify':v,'needs_runtime':True}
   r=await asyncio.to_thread(self.library.merge,game['id'],{'compat_tool':d['path']})
   if r.get('ok'):
    fixed=r['game'];await asyncio.to_thread(self.restage,fixed);await asyncio.to_thread(self.steam.catalog_stage,entry,fixed);vv=await self.verify_catalog(catalog_id)
    if vv.get('ok'):return {'ok':True,'repaired':True,'method':'proton-rebind','game':fixed,'verify':vv}
    game=fixed;v=vv;failed={str(c.get('id')) for c in (vv.get('checks') or []) if not c.get('ok')}
  elif runner=='umu':
   if 'runner_tool' in failed:
    return {'ok':False,'error':tr('umu-run introuvable : installer UMU avant de réparer ce jeu', 'umu-run not found: install UMU before repairing this game'),'verify':v,'needs_runtime':True}
   # A stale explicit Proton path should not block UMU: clearing PROTONPATH lets
   # umu-launcher use its managed/default Proton as documented.
   r=await asyncio.to_thread(self.library.merge,game['id'],{'compat_tool':''})
   if r.get('ok'):
    fixed=r['game'];await asyncio.to_thread(self.restage,fixed);await asyncio.to_thread(self.steam.catalog_stage,entry,fixed);vv=await self.verify_catalog(catalog_id)
    if vv.get('ok'):return {'ok':True,'repaired':True,'method':'umu-proton-fallback','game':fixed,'verify':vv}
    game=fixed;v=vv;failed={str(c.get('id')) for c in (vv.get('checks') or []) if not c.get('ok')}
  elif runner=='wine':
   return {'ok':False,'error':tr('Wine introuvable : installer Wine avant de réparer ce jeu', 'Wine not found: install Wine before repairing this game'),'verify':v,'needs_runtime':True}
 if failed and failed <= {'steam_launcher'}:
  await asyncio.to_thread(self.restage,game);await asyncio.to_thread(self.steam.catalog_stage,entry,game)
  vv=await self.verify_catalog(catalog_id)
  return {'ok':bool(vv.get('ok')),'repaired':True,'method':'launcher-restage','restaged':True,'verify':vv,'game':game,**({} if vv.get('ok') else {'error':tr('Lanceur Steam non restauré', 'Steam launcher not restored')})}
 # If files still contain another viable launcher, repair locally without downloading anything.
 install_dir=Path(str(game.get('install_dir') or '')) if game.get('install_dir') else None
 if not game.get('flatpak_app_id') and install_dir and await asyncio.to_thread(install_dir.is_dir):
  try:cands=await asyncio.to_thread(self.installer._candidates,install_dir)
  except Exception:cands=[]
  old=Path(str(game.get('executable') or ''))
  is_exe=lambda x:x.suffix.lower()=='.exe'
  # Only relink when the choice is unambiguous: same file name moved elsewhere in the
  # tree, or the single candidate of the same binary family. Picking cands[0] could
  # silently turn an uninstaller/redist into "the game" and report success.
  same_name=[x for x in cands if old.name and x.name==old.name]
  family=[x for x in cands if is_exe(x)==is_exe(old)] if old.name else cands
  exe=same_name[0] if len(same_name)==1 else (family[0] if len(family)==1 else None)
  if exe is not None:
   r=await asyncio.to_thread(self.library.merge,game['id'],{'executable':str(exe),'executable_candidates':[str(x) for x in cands[:50]]})
   if r.get('ok'):
    fixed=r['game'];await asyncio.to_thread(self.restage,fixed);await asyncio.to_thread(self.steam.catalog_stage,entry,fixed)
    vv=await self.verify_catalog(catalog_id)
    if vv.get('ok'):return {'ok':True,'repaired':True,'method':'local-rescan','game':fixed,'verify':vv}
 source=v.get('source') or {}
 if not source.get('provider') or not source.get('id'):
  return {'ok':False,'error':tr('Source originale indisponible : réparation automatique impossible', 'Original source unavailable: automatic repair impossible'),'verify':v}
 # Reinstall *over* the existing folder when possible: the torrent pipeline then uses
 # its transactional overlay (restores missing/corrupt files, keeps saves/mods/configs)
 # instead of a fresh install that rmtree's the game directory.
 target=str(game.get('install_dir') or '')
 adopted_external=bool(game.get('adopted_shortcut') and game.get('adopted_external'))
 target_ok=bool(target and await asyncio.to_thread(Path(target).is_dir))
 if target_ok and not game.get('flatpak_app_id') and (self.installer._managed(target) or adopted_external):
  extra={'catalog_id':catalog_id,'catalog_provider':source['provider'],'catalog_source_id':source['id'],
         'dlcs':(await asyncio.to_thread(self.extras.config,catalog_id)).get('dlcs',[]),'update_mode':True,'repair_mode':True,
         'update_target_game_id':game.get('id'),'update_target_dir':target,'update_from_version':game.get('version'),
         'adopted_external_update':adopted_external}
  r=await self.install(source['provider'],source['id'],extra)
 else:
  r=await self.install_catalog(catalog_id,source['provider'],source['id'])
 if not r.get('ok'):return {'ok':False,'error':r.get('error') or tr('Réinstallation impossible', 'Reinstall failed'),'verify':v,'install':r}
 if r.get('queued'):
  return {'ok':True,'repaired':False,'queued':True,'method':'reinstall-queued','message':tr('Réparation ajoutée aux téléchargements', 'Repair added to the downloads'),'verify':v,'install':r,'torrent_job':r.get('torrent_job')}
 fresh=await asyncio.to_thread(self.catalog.reconcile,catalog_id) or entry
 g2=await asyncio.to_thread(self.library.get,fresh.get('installed_game_id')) if fresh.get('installed_game_id') else r.get('game')
 if g2:
  await asyncio.to_thread(self.restage,g2);await asyncio.to_thread(self.steam.catalog_stage,fresh,g2)
 vv=await self.verify_catalog(catalog_id)
 return {'ok':bool(vv.get('ok')),'repaired':True,'method':'reinstall','game':g2,'verify':vv,'install':r,**({} if vv.get('ok') else {'error':tr('Réinstallation terminée mais la vérification reste en échec', 'Reinstall finished but the check still fails')})}
