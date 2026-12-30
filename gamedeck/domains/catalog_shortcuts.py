from ..core.steam_native import adopted_game_id, choose_install_root, detect_version, is_launcher_executable, match_catalog, _path as shortcut_path
from ..core.version_override import effective_game_version, manual_game_version
from pathlib import Path
import time
from ..core.community_shortcut_identity import is_community_launcher
from .catalog_native_steam import CatalogNativeSteamDomain
from .catalog_shortcut_match import shortcut_match
from ..core.i18n import tr
from ..core.title_lookalikes import latin_lookalikes


class CatalogShortcutDomain(CatalogNativeSteamDomain):

  def _is_gamedeck_launcher(self, path):
   """Ownership check must follow aliases; Steam shortcuts may point through symlinks."""
   try:
    exe=Path(path).resolve()
    root=Path(self.steam.launcher_dir).resolve()
    return exe==root or root in exe.parents
   except (OSError, RuntimeError):
    return False

  def match_existing_shortcut(self,info):
   info=dict(info or {})
   if is_community_launcher(info.get('executable'),getattr(getattr(self,'steam',None),'launcher_dir',None)):return {'ok':True,'matched':False,'reason':'community_launcher'}
   title=str(info.get('title') or '').strip()[:240]
   try:store_appid=int(info.get('store_appid') or 0)
   except Exception:store_appid=0
   r=shortcut_match(self.catalog,title,store_appid)
   # Never offer to adopt a shortcut already managed by another catalog entry.
   try:steam_appid=int(info.get('steam_appid') or 0)
   except Exception:steam_appid=0
   existing=self.catalog.by_appid(steam_appid) if steam_appid else None
   if existing:
    if existing.get('installed') or existing.get('installed_game_id'):
     return {'ok':True,'already_managed':True,'catalog':existing,'matched':True,'score':1.0}
    # mark_uninstalled/reconcile can retain the historical Steam AppID after the
    # library row vanished. For an external shortcut this is a recoverable orphan,
    # not an already-managed installation. Only offer re-adoption when the shortcut
    # title still matches that exact catalogue entry; a stale/colliding AppID must
    # never bind a different game automatically.
    same=match_catalog([existing],title,store_appid,5,strict=True)
    if same.get('matched'):
     return {'ok':True,'matched':True,'already_managed':False,'recoverable_binding':True,
             'game':existing,'catalog':existing,'score':same.get('score',1.0)}
   return {'ok':True,**r}

  def adopt_existing_shortcut(self,catalog_id,info):
   info=dict(info or {})
   if is_community_launcher(info.get('executable'),getattr(getattr(self,'steam',None),'launcher_dir',None)):return {'ok':False,'error':tr('Un client communautaire ne peut pas être adopté comme un jeu', 'A community client cannot be adopted as a game')}
   entry=self.catalog.get(catalog_id)
   if not entry:return {'ok':False,'error':'Catalog entry not found'}
   try:app_id=int(info.get('steam_appid') or 0)
   except Exception:app_id=0
   if app_id<=0:return {'ok':False,'error':tr('Raccourci Steam non reconnu', 'Steam shortcut not recognised')}
   other=self.catalog.by_appid(app_id)
   if other and other.get('id')!=catalog_id:return {'ok':False,'error':tr('Ce raccourci Steam est déjà géré par une autre entrée du Catalogue', 'This Steam shortcut is already managed by another Catalog entry')}
   if entry.get('installed_game_id'):
    current=self.library.get(entry.get('installed_game_id'))
    if current and int(current.get('steam_appid') or 0)!=app_id:
     return {'ok':False,'error':tr('Cette entrée du Catalogue est déjà liée à une autre installation', 'This Catalog entry is already tied to another install')}
   exe=shortcut_path(info.get('executable'));start=shortcut_path(info.get('start_dir'))
   if not exe or not exe.is_file():return {'ok':False,'error':tr('Exécutable du raccourci introuvable ou non absolu', 'Shortcut executable not found or not absolute')}
   if self._is_gamedeck_launcher(exe):
    return {'ok':False,'error':tr('Ce raccourci est déjà un lanceur du Catalogue', 'This shortcut is already a Catalog launcher')}
   if is_launcher_executable(exe):
    return {'ok':False,'error':tr(f'Ce raccourci lance {exe.name} (lanceur/wrapper), pas le jeu : adoption refusée', f'This shortcut starts {exe.name} (launcher/wrapper), not the game: adoption refused')}
   root,why=choose_install_root(exe,start,self.home)
   if root is None:return {'ok':False,'error':tr(f'Dossier du jeu non sûr ({why}) : adoption refusée', f'Game folder not safe ({why}): adoption refused')}
   for row in self.library.list():
    if int(row.get('steam_appid') or 0)==app_id:continue
    try:
     same_exe=Path(str(row.get('executable') or '')).expanduser().resolve()==exe.resolve() if row.get('executable') else False
     same_root=Path(str(row.get('install_dir') or '')).expanduser().resolve()==root.resolve() if row.get('install_dir') else False
    except OSError:same_exe=same_root=False
    if same_exe or same_root:
     return {'ok':False,'error':tr('Conflit : ce chemin est déjà géré par une autre entrée du Catalogue', 'Conflict: this path is already managed by another Catalog entry'),'conflict_game_id':row.get('id')}
   ver=detect_version(root,exe)
   # A matching title/version cannot identify the user's original repack/source.
   game={
    'id':adopted_game_id(app_id),'title':latin_lookalikes(info.get('title') or entry.get('title') or exe.stem)[:240],   # « Split Fictiоn » is kept as « Split Fiction »
    'executable':str(exe),'install_dir':str(root),'runner':'native','source':'steam-adopted',
    'catalog_id':catalog_id,'catalog_provider':None,'catalog_source_id':None,
    'steam_appid':app_id,'adopted_shortcut':True,'adopted_external':True,'launch_backend':'steam-shortcut',
    'original_steam_exe':str(exe),'original_steam_start_dir':str(start or root),
    'version':ver.get('version') or None,'manual_version':None,'adopted_version_method':ver.get('method'),'adopted_version_confidence':ver.get('confidence',0),
   }
   self.library.add(game)
   cr=self.catalog.adopt(catalog_id,game,app_id)
   if not cr.get('ok'):
    self.library.remove(game['id']);return cr
   return {'ok':True,'game':game,'catalog':cr.get('game'),'version_detection':ver,'same_install_dir':str(root)}

  def refresh_adopted_shortcut(self,catalog_id,info):
   entry=self.catalog.get(catalog_id) or {};gid=entry.get('installed_game_id');game=self.library.get(gid) if gid else None
   if not game or not game.get('adopted_shortcut'):return {'ok':False,'error':tr('Jeu adopté introuvable', 'Adopted game not found')}
   info=dict(info or {})
   try:app_id=int(info.get('steam_appid') or 0)
   except Exception:app_id=0
   if app_id!=int(game.get('steam_appid') or 0):return {'ok':False,'error':tr('Le raccourci Steam ne correspond plus à ce jeu', 'The Steam shortcut no longer matches this game')}
   exe=shortcut_path(info.get('executable'));start=shortcut_path(info.get('start_dir'))
   if not exe or not exe.is_file():return {'ok':False,'error':tr('Nouveau chemin du raccourci introuvable', 'New shortcut path not found')}
   if self._is_gamedeck_launcher(exe):return {'ok':False,'error':tr('Le raccourci pointe vers un lanceur du Catalogue', 'The shortcut points to a Catalog launcher')}
   if is_launcher_executable(exe):return {'ok':False,'error':tr(f'Le raccourci lance maintenant {exe.name} (lanceur/wrapper)', f'The shortcut now starts {exe.name} (launcher/wrapper)')}
   root,why=choose_install_root(exe,start,self.home)
   if root is None:return {'ok':False,'error':tr(f'Nouveau dossier non sûr ({why})', f'New folder not safe ({why})')}
   old_exe=str(game.get('executable') or '');old_root=str(game.get('install_dir') or '')
   if str(exe)==old_exe and str(root)==old_root:return {'ok':True,'changed':False,'game':game,'catalog':entry}
   for row in self.library.list():
    if row.get('id')==game.get('id'):continue
    try:
     if (row.get('executable') and Path(str(row['executable'])).expanduser().resolve()==exe.resolve()) or (row.get('install_dir') and Path(str(row['install_dir'])).expanduser().resolve()==root.resolve()):
      return {'ok':False,'error':tr('Conflit : le nouveau chemin est déjà géré par le Catalogue', 'Conflict: the new path is already managed by the Catalog')}
    except OSError:pass
   ver=detect_version(root,exe)
   patch={'executable':str(exe),'install_dir':str(root),'original_steam_exe':str(exe),'original_steam_start_dir':str(start or root)}
   # A controller-entered version is explicit user state. Path refresh/detection may
   # discover a different build hint, but it must not silently replace that override.
   if ver.get('version') and not manual_game_version(game):
    patch['version']=ver['version'];patch['adopted_version_method']=ver.get('method')
   r=self.library.merge(game['id'],patch)
   if not r.get('ok'):return r
   fresh=r['game'];self.catalog.mark_installed(catalog_id,fresh)
   return {'ok':True,'changed':True,'moved':old_root!=str(root),'old_install_dir':old_root,'game':fresh,'catalog':self.catalog.reconcile(catalog_id),'version_detection':ver}

  def set_adopted_version(self,catalog_id,version):
   entry=self.catalog.get(catalog_id) or {};gid=entry.get('installed_game_id');game=self.library.get(gid) if gid else None
   if not game or not (game.get('adopted_shortcut') or game.get('steam_native_link')):return {'ok':False,'error':tr('Jeu lié/adopté introuvable', 'Linked/adopted game not found')}
   version=str(version or '').strip()[:80]
   if not version:return {'ok':False,'error':tr('Version vide', 'Empty version')}
   r=self.library.merge(game['id'],{'version':version,'manual_version':version,'manual_version_set_at':int(time.time()),'adopted_version_method':'manual'})
   if not r.get('ok'):return r
   fresh=r['game'];self.catalog.mark_installed(catalog_id,fresh)
   catalog=self.catalog.reconcile(catalog_id)
   try:self.history.add('local-version',status='ok',catalog_id=catalog_id,game_id=fresh.get('id'),title=fresh.get('title'),detail=f'Version locale définie : {effective_game_version(fresh)}')
   except Exception:pass
   return {'ok':True,'game':fresh,'catalog':catalog}

  def detach_catalog(self,catalog_id):
   entry=self.catalog.get(catalog_id)
   if not entry:return {'ok':False,'error':'Catalog entry not found'}
   gid=entry.get('installed_game_id');game=self.library.get(gid) if gid else None
   if not game or not (game.get('adopted_shortcut') or game.get('steam_native_link')):
    return {'ok':False,'error':tr('Cette installation n’est pas liée/adoptée', 'This install is not linked/adopted')}
   # Deliberately leave the Steam shortcut and every game file untouched.
   self.library.remove(game['id'])
   r=self.catalog.detach_adopted(catalog_id)
   if r.get('ok'):from ..core.community_orphans import mark_game_removed;mark_game_removed(self,game['id'])
   if r.get('ok'):self.history.add('detach',catalog_id=catalog_id,game_id=game.get('id'),title=entry.get('title'),detail='Installation Steam/raccourci et fichiers conservés')
   return {'ok':bool(r.get('ok')),'detached':bool(r.get('ok')),'kept_files':game.get('install_dir'),'kept_steam_appid':game.get('steam_appid'),'catalog':r.get('game'),'error':r.get('error')}
