
import time
from ..core.i18n import tr


class BackupDomain:

  def catalog_saves(self,catalog_id):
   if not self.catalog.get(catalog_id):return {'ok':False,'error':'Catalog entry not found'}
   entry=self.catalog.get(catalog_id) or {};game=self.library.get(entry.get('installed_game_id')) if entry.get('installed_game_id') else None
   from .saves_health import last_copy   # The latest copy, GameDeck's or Ludusavi's, for the uninstall confirmation
   latest=last_copy(self,catalog_id,{str(entry.get('title') or ''),str((game or {}).get('title') or '')})
   # A game without a folder of its own set is « non configuré » (save_sync.status), not a failed call
   status=self.save_sync.status(catalog_id);saves=None
   if game:   # What Ludusavi finds now — no save yet, a folder it does not cover, saves never copied
    from .saves_health import states
    try:saves=next(iter(states(self,only=catalog_id).values()),None)
    except Exception:saves=None
   can_copy=bool(status.get('configured')) or bool(saves and saves.get('state') in ('pending','changed'))
   return {**status,'auto':bool(self.settings.get().get('saves_auto_backup',True)),'root':str(self.save_sync.dest_root()),'home':str(self.home),'last_copy':latest,'saves':saves,'can_copy':can_copy}

  def copy_catalog_saves(self,catalog_id):
   if not self.catalog.get(catalog_id):return {'ok':False,'error':'Catalog entry not found'}
   from .saves_health import copy_now   # « Copier puis désinstaller »
   return copy_now(self,catalog_id)

  def saves_health(self):
   from .saves_health import health
   return health(self)

  def backup_catalog_saves(self,catalog_id):
   if not self.catalog.get(catalog_id):return {'ok':False,'error':'Catalog entry not found'}
   return self.save_sync.backup(catalog_id,reason='manuel',force=False)

  def restore_catalog_saves(self,catalog_id,snapshot_id):
   if not self.catalog.get(catalog_id):return {'ok':False,'error':'Catalog entry not found'}
   with self._controller_lock:running=bool(self._active_apps)
   if running:return {'ok':False,'error':tr('Quitter le jeu avant de restaurer ses sauvegardes', 'Quit the game before restoring its saves')}
   return self.save_sync.restore(catalog_id,snapshot_id)

  def delete_catalog_save(self,catalog_id,snapshot_id):
   if not self.catalog.get(catalog_id):return {'ok':False,'error':'Catalog entry not found'}
   return self.save_sync.delete(catalog_id,snapshot_id)

  def state_backup_create(self):
   started=int(time.time());maintenance=getattr(self,'_maintenance_set',lambda **_patch:None)
   maintenance(kind='state-backup',phase='starting',current=tr('Préparation de la sauvegarde', 'Preparing the backup'),progress=0,done=0,total=0,detail='',error='',started_at=started,finished_at=0)
   def progress(**patch):maintenance(kind='state-backup',**patch)
   out=self.state_backup.create(self.VERSION,progress=progress)
   if out.get('ok'):
    maintenance(kind='state-backup',phase='done',current=tr('Sauvegarde terminée', 'Backup finished'),progress=100,done=int(out.get('files') or 0),total=int(out.get('files') or 0),detail=tr(f"{int(out.get('bytes') or 0)} octets sauvegardés", f"{int(out.get('bytes') or 0)} bytes backed up"),error='',finished_at=int(time.time()))
   else:
    maintenance(kind='state-backup',phase='error',current=tr('Sauvegarde interrompue', 'Backup interrupted'),error=str(out.get('error') or tr('Sauvegarde impossible', 'Backup failed'))[:500],finished_at=int(time.time()))
   return out

 
  def state_backup_restore(self,path):
   started=int(time.time());maintenance=getattr(self,'_maintenance_set',lambda **_patch:None)
   maintenance(kind='state-restore',phase='starting',current=tr('Préparation de la restauration', 'Preparing the restore'),progress=0,done=0,total=0,detail='',error='',started_at=started,finished_at=0)
   def progress(**patch):maintenance(kind='state-restore',**patch)
   out=self.state_backup.restore(path,self.VERSION,progress=progress)
   if out.get('ok'):
    restored=int(out.get('restored') or 0)
    maintenance(kind='state-restore',phase='done',current=tr('Restauration terminée', 'Restore finished'),progress=100,done=restored,total=restored,detail=tr('Rechargement Decky requis', 'Decky reload required'),error='',finished_at=int(time.time()))
   else:
    maintenance(kind='state-restore',phase='error',current=tr('Restauration interrompue', 'Restore interrupted'),error=str(out.get('error') or tr('Restauration impossible', 'Restore failed'))[:500],finished_at=int(time.time()))
   return out
