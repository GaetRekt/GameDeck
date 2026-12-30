"""Native Steam install linking without taking ownership of Steam files."""
from pathlib import Path

from ..core.steam_native_install import native_steam_install, native_steam_game_id
from ..core.steam_native_version import detect_version
from ..core.i18n import tr


class CatalogNativeSteamDomain:
  def native_steam_install_status(self,catalog_id,app_id):
   entry=self.catalog.get(catalog_id)
   if not entry:return {'ok':False,'installed':False,'error':'Catalog entry not found'}
   try:aid=int(app_id or 0);bound=int(entry.get('store_appid') or 0)
   except (TypeError,ValueError):return {'ok':False,'installed':False,'error':tr('Ce jeu Steam n’est pas reconnu', 'This Steam game is not recognised')}
   if aid<=0 or aid>=0x80000000:return {'ok':False,'installed':False,'error':tr('Ce jeu Steam n’est pas reconnu', 'This Steam game is not recognised')}
   if bound!=aid:
    return {'ok':False,'installed':False,'identity_mismatch':True,
            'error':tr(f'Association refusée : cette fiche du Catalogue est liée à un autre jeu Steam (n° {bound or "inconnu"}), pas au n° {aid}', f'Link refused: this Catalog entry is tied to another Steam game (no. {bound or "unknown"}), not no. {aid}')}
   st=native_steam_install(self.home,aid)
   if entry.get('installed') and entry.get('installed_game_id'):
    row=self.library.get(entry.get('installed_game_id')) or {}
    st['already_managed']=True;st['steam_native_link']=bool(row.get('steam_native_link'))
   return st

  def link_native_steam_install(self,catalog_id,app_id):
   entry=self.catalog.get(catalog_id)
   if not entry:return {'ok':False,'error':'Catalog entry not found'}
   try:aid=int(app_id or 0);bound=int(entry.get('store_appid') or 0)
   except (TypeError,ValueError):return {'ok':False,'error':tr('Ce jeu Steam n’est pas reconnu', 'This Steam game is not recognised')}
   if aid<=0 or aid>=0x80000000:return {'ok':False,'error':tr('Ce jeu Steam n’est pas reconnu', 'This Steam game is not recognised')}
   # Store AppID is the strongest identity available. Never title-match here: this is the
   # guard that prevents another Forza/ETS2 style cross-game bind.
   if bound!=aid:
    return {'ok':False,'identity_mismatch':True,'error':tr(f'Liaison refusée : le catalogue parle du jeu Steam n° {bound or "inconnu"}, Steam du n° {aid}', f'Link refused: the catalogue means Steam game no. {bound or "unknown"}, Steam no. {aid}')}
   st=native_steam_install(self.home,aid)
   if not st.get('ok'):return st
   if not st.get('installed'):return {'ok':False,'not_installed':True,'error':tr('Ce jeu Steam n’est pas installé localement', 'This Steam game is not installed locally')}
   install=Path(str(st.get('install_dir') or '')).expanduser()
   if not install.is_dir():return {'ok':False,'error':tr('Dossier Steam introuvable', 'Steam folder not found')}
   existing_id=str(entry.get('installed_game_id') or '')
   if existing_id:
    current=self.library.get(existing_id) or {}
    if current.get('steam_native_link') and int(current.get('steam_appid') or 0)==aid:
     return {'ok':True,'already':True,'game':current,'catalog':entry,'steam':st}
    return {'ok':False,'already_managed':True,'error':tr('Cette entrée du Catalogue est déjà liée à une autre installation', 'This Catalog entry is already tied to another install')}
   other_catalog=self.catalog.by_appid(aid)
   if other_catalog and str(other_catalog.get('id') or '')!=str(catalog_id) and (other_catalog.get('installed') or other_catalog.get('installed_game_id')):
    return {'ok':False,'identity_collision':True,'error':tr('Ce jeu Steam est déjà suivi par une autre fiche du Catalogue', 'This Steam game is already followed by another Catalog entry'),'conflict_catalog_id':other_catalog.get('id')}
   try:install_real=install.resolve(strict=True)
   except OSError:return {'ok':False,'error':tr('Dossier Steam inaccessible', 'Steam folder unreachable')}
   for row in self.library.list():
    if str(row.get('catalog_id') or '')==str(catalog_id):continue
    try:row_root=Path(str(row.get('install_dir') or '')).expanduser().resolve(strict=True) if row.get('install_dir') else None
    except OSError:row_root=None
    if int(row.get('steam_appid') or 0)==aid or (row_root is not None and row_root==install_real):
     return {'ok':False,'identity_collision':True,'error':tr('Cette installation Steam est déjà liée à une autre entrée du Catalogue', 'This Steam install is already tied to another Catalog entry'),'conflict_game_id':row.get('id')}
   ver=detect_version(install,None)
   # A matching title/version cannot identify the user's original repack/source.
   game={
    'id':native_steam_game_id(aid),'title':str(st.get('title') or entry.get('title') or f'Steam {aid}')[:240],
    'executable':'','install_dir':str(install),'runner':'native','source':'steam-native-linked',
    'catalog_id':catalog_id,'catalog_provider':None,'catalog_source_id':None,
    'steam_appid':aid,'store_appid':aid,'steam_native_link':True,'adopted_shortcut':False,'adopted_external':True,
    'launch_backend':'steam-native','steam_manifest':str(st.get('manifest') or ''),'steam_library_root':str(st.get('library_root') or ''),
    'steam_buildid':str(st.get('buildid') or ''),'steam_native_update_safe':bool(st.get('update_safe')),
    'version':ver.get('version') or None,'manual_version':None,'adopted_version_method':ver.get('method'),'adopted_version_confidence':ver.get('confidence',0),
   }
   self.library.add(game)
   catalog=self.catalog.mark_installed(catalog_id,game)
   if not catalog:
    self.library.remove(game['id']);return {'ok':False,'error':tr('Impossible d’enregistrer la liaison catalogue', 'Could not save the catalogue link')}
   try:self.history.add('steam-native-link',status='ok',catalog_id=catalog_id,game_id=game['id'],title=entry.get('title'),detail=f'AppID {aid} · installation Steam conservée')
   except Exception:pass
   try:self.logs.add('info',f'steam-native-link · catalog={catalog_id} · appid={aid} · buildid={st.get("buildid") or "?"}')
   except Exception:pass
   return {'ok':True,'game':game,'catalog':catalog,'steam':st,'version_detection':ver}
