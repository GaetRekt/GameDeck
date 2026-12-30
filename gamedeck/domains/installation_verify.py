import shutil
import subprocess
from ..core.runners import find_executable
from ..core.runtime_metrics import observed_async
from ..services.verification_probe import verify_thread, verify_async, file_sha256
from pathlib import Path
from ..services.repair import repair_catalog
from ..core.redaction import redact_text
from ..providers.gamesourcehub_downloads import resolve_catalog_source
from ..core.checksum_format import sha256_digest
from ..core.i18n import tr


class InstallationVerifyMixin:
  @observed_async("verify.total")
  async def verify_catalog(self,catalog_id):
   entry=await verify_thread('catalog',self.catalog.reconcile,catalog_id)
   if not entry:return {'ok':False,'error':'Catalog entry not found'}
   gid=entry.get('installed_game_id')
   if not gid:return {'ok':False,'error':tr('Jeu non installé', 'Game not installed'),'installed':False,'checks':[]}
   game=await verify_thread('library',self.library.get,gid)
   if not game:return {'ok':False,'error':tr('Entrée de bibliothèque installée introuvable', 'Installed library entry not found'),'installed':True,'checks':[{'id':'library','ok':False}]}
   checks=[];install_dir=Path(str(game.get('install_dir') or '')) if game.get('install_dir') else None
   storage_online=True
   if install_dir and getattr(self,'storage',None) is not None:
    try:storage_online=bool(await verify_thread('storage',self.storage.external_path_available,install_dir))
    except Exception:storage_online=False
   if install_dir:
    checks.append({'id':'storage','label':tr('Volume de stockage', 'Storage drive'),'ok':storage_online,'path':str(install_dir),**({} if storage_online else {'detail':tr('Volume externe indisponible', 'External drive unavailable')})})
    install_dir_ok=bool(storage_online and await verify_thread('install_dir',install_dir.is_dir))
    checks.append({'id':'install_dir','label':tr('Dossier installation', 'Install folder'),'ok':install_dir_ok,'path':str(install_dir),**({} if storage_online else {'detail':tr('Volume externe indisponible', 'External drive unavailable')})})
   exe=Path(str(game.get('executable') or '')) if game.get('executable') else None
   native_steam=bool(game.get('steam_native_link'))
   if native_steam:
    from ..core.steam_native_install import native_steam_install
    st=await verify_thread('native_manifest',native_steam_install,self.home,game.get('steam_appid') or game.get('store_appid'))
    try:manifest_path_ok=bool(st.get('installed') and install_dir and Path(str(st.get('install_dir') or '')).resolve(strict=True)==install_dir.resolve(strict=True))
    except OSError:manifest_path_ok=False
    checks.append({'id':'steam_manifest','label':tr('Manifest Steam natif', 'Native Steam manifest'),'ok':manifest_path_ok,'path':str(st.get('manifest') or ''),'detail':(tr('Jeu et dossier confirmés par Steam', 'Game and folder confirmed by Steam') if manifest_path_ok else st.get('error') or tr('Appmanifest/dossier Steam non concordant', 'Steam appmanifest/folder do not match'))})
    exe_ok=True
   else:
    exe_ok=bool(storage_online and exe and await verify_thread('executable',exe.is_file))
    checks.append({'id':'executable','label':tr('Lanceur', 'Launcher'),'ok':exe_ok,'path':str(exe) if exe else '',**({} if storage_online else {'detail':tr('Volume externe indisponible', 'External drive unavailable')})})
   runner=str(game.get('runner') or 'native')
   if runner=='wine':
    wine=find_executable('wine',self.home);checks.append({'id':'runner_tool','label':'Wine','ok':bool(wine),'path':str(wine or '')})
   elif runner=='proton':
    selected=str(game.get('compat_tool') or '');compat=getattr(self,'compat',None)
    if not selected and compat:selected=str((compat.default() or {}).get('path') or '')
    if selected or compat is not None:
     proton=Path(selected)/'proton' if selected else None;proton_ok=bool(proton and await verify_thread('runner',proton.is_file))
     checks.append({'id':'runner_tool','label':'Proton','ok':proton_ok,'path':selected})
   elif runner=='umu':
    umu=find_executable('umu-run',self.home);checks.append({'id':'runner_tool','label':'UMU','ok':bool(umu),'path':str(umu or '')});selected=str(game.get('compat_tool') or '')
    if selected and ('/' in selected or selected.startswith('~')):
     pp=Path(selected).expanduser()/'proton';checks.append({'id':'compat_tool','label':'Proton UMU selectionne','ok':await verify_thread('runner',pp.is_file),'path':selected})
   if game.get('flatpak_app_id'):
    flatpak=shutil.which('flatpak');ok=False;detail=tr('Flatpak introuvable', 'Flatpak not found')
    if flatpak:
     try:
      run=self.user.run if getattr(self,'user',None) else subprocess.run
      r=await verify_thread('flatpak',run,[flatpak,'info',str(game['flatpak_app_id'])],capture_output=True,text=True,timeout=30);ok=r.returncode==0;detail=(r.stderr or r.stdout or '').strip()[-500:]
     except Exception as ex:detail=redact_text(ex)
    checks.append({'id':'flatpak','label':'Application Flatpak','ok':ok,'detail':detail})
   source_id=game.get('catalog_source_id') or entry.get('installed_source_id');provider_id=game.get('catalog_provider') or entry.get('installed_source');source=None
   if provider_id and source_id:
    p=self.providers.providers.get(provider_id)
    if p:
     try:source=await verify_async('source',resolve_catalog_source(p,source_id,entry))
     except Exception as ex:checks.append({'id':'source','label':'Source originale','ok':False,'detail':redact_text(ex)})
   if source:
    checks.append({'id':'source','label':'Source originale','ok':True,'detail':f'{provider_id}:{source_id}'})
    # « sha256:<hex> » is the documented format: comparing it whole to a bare digest failed every such game (SuperTux).
    checksum=sha256_digest(source.get('checksum'));filename=str(source.get('filename') or '')
    same_version=not source.get('version') or not game.get('version') or str(source.get('version'))==str(game.get('version'))
    if checksum and same_version and exe and exe_ok and (not filename or exe.name==filename):
     got=await verify_thread('checksum',file_sha256,exe);checks.append({'id':'checksum','label':'SHA-256','ok':got==checksum,'expected':checksum,'actual':got})
   launcher=game.get('steam_launcher')
   if launcher:checks.append({'id':'steam_launcher','label':tr('Lanceur Steam du Catalogue', 'Catalog Steam launcher'),'ok':await verify_thread('steam_launcher',Path(str(launcher)).is_file),'path':str(launcher)})
   critical={'storage','install_dir','executable','steam_manifest','flatpak','checksum','steam_launcher','runner_tool','compat_tool'};ok=all(c.get('ok') for c in checks if c.get('id') in critical)
   return {'ok':ok,'installed':True,'catalog_id':catalog_id,'game_id':gid,'game':game,'checks':checks,'repairable':not native_steam,'source':{'provider':provider_id,'id':source_id} if provider_id and source_id else None}

  async def repair_catalog(self,catalog_id):return await repair_catalog(self,catalog_id)

  async def repair_catalog_logged(self,catalog_id):
   r=await self.repair_catalog(catalog_id);e=await verify_thread('catalog',self.catalog.get,catalog_id) or {}
   await verify_thread('history',self.history.add,'repair',status='queued' if r.get('queued') else ('ok' if r.get('ok') else 'error'),catalog_id=catalog_id,game_id=e.get('installed_game_id') or '',title=e.get('title'),detail=r.get('error') or r.get('message') or r.get('method') or 'Réparation terminée')
   return r
