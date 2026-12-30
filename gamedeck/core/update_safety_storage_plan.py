import os
import shutil
from pathlib import Path
from .safety import is_within
from .update_safety_shared import RESERVE_BYTES, MAX_OVERLAY_ENTRIES
from .i18n import tr


class UpdateSafetyStoragePlanMixin:
    @staticmethod
    def _path_size(path: Path):
        try:
            if path.is_symlink() or not path.is_file():return 0
            return int(path.stat().st_size)
        except OSError:return 0

    @classmethod
    def _tree_size(cls,path:Path):
        path=Path(path)
        if path.is_symlink():return 0
        if path.is_file():return cls._path_size(path)
        total=0
        if path.is_dir():
            for p in path.rglob('*'):total+=cls._path_size(p)
        return total

    @staticmethod
    def _existing_anchor(path:Path):
        p=Path(path)
        while not p.exists() and p!=p.parent:p=p.parent
        return p

    @classmethod
    def _disk_free(cls,path:Path):
        try:return int(shutil.disk_usage(cls._existing_anchor(Path(path))).free)
        except OSError:return None

    @classmethod
    def _same_filesystem(cls,a:Path,b:Path):
        try:return os.stat(cls._existing_anchor(Path(a))).st_dev==os.stat(cls._existing_anchor(Path(b))).st_dev
        except OSError:return None

    @classmethod
    def plan_overlay(cls,src,dst,free_bytes=None):
        src,dst=Path(src),Path(dst)
        if not src.is_dir() or src.is_symlink():raise RuntimeError(tr(f'Source overlay invalide : {src}', f'Invalid overlay source: {src}'))
        entries=sorted(src.rglob('*'),key=lambda x:(len(x.relative_to(src).parts),str(x.relative_to(src)).lower()))
        if len(entries)>MAX_OVERLAY_ENTRIES:raise RuntimeError(tr(f'Copie refusée : plus de {MAX_OVERLAY_ENTRIES:,} fichiers', f'Copy refused: more than {MAX_OVERLAY_ENTRIES:,} files'))
        files=0;source_bytes=backup_bytes=growth_bytes=largest_file=0
        for item in entries:
            rel=item.relative_to(src);out=dst/rel
            if not is_within(out,dst):raise RuntimeError(tr(f'Chemin overlay refusé : {rel}', f'Overlay path refused: {rel}'))
            if item.is_symlink():
                try:resolved=(item.parent/os.readlink(item)).resolve()
                except OSError as ex:raise RuntimeError(tr(f'Lien overlay illisible : {rel}: {ex}', f'Overlay link unreadable: {rel}: {ex}')) from ex
                if not is_within(resolved,src,allow_equal=True):raise RuntimeError(tr(f'Lien overlay refusé : {rel}', f'Overlay link refused: {rel}'))
                if out.exists() or out.is_symlink():backup_bytes+=cls._tree_size(out)
                continue
            if item.is_dir():
                if out.exists() and not out.is_dir():backup_bytes+=cls._tree_size(out)
                continue
            if not item.is_file():continue
            files+=1;size=cls._path_size(item);source_bytes+=size;largest_file=max(largest_file,size)
            if out.exists() or out.is_symlink():
                old=cls._tree_size(out);backup_bytes+=old;growth_bytes+=max(0,size-old)
            else:growth_bytes+=size
        if free_bytes is None:
            try:free_bytes=int(shutil.disk_usage(dst.parent if dst.parent.exists() else src.parent).free)
            except OSError:free_bytes=0
        required=backup_bytes+growth_bytes+largest_file+RESERVE_BYTES
        return {'entries':len(entries),'files':files,'source_bytes':source_bytes,'backup_bytes':backup_bytes,'growth_bytes':growth_bytes,'largest_file':largest_file,'reserve_bytes':RESERVE_BYTES,'required_bytes':required,'free_bytes':int(free_bytes or 0)}

    def plan_overlay_storage(self,src,dst,move_source=False,keep_snapshot=False):
        src,dst=Path(src),Path(dst);target_free=self._disk_free(dst);backup_free=self._disk_free(self.active);same_fs=self._same_filesystem(dst,self.active)
        if target_free is None:raise RuntimeError(tr('Espace disque du jeu illisible : mise à jour annulée par sécurité', 'Game disk space unreadable: update cancelled for safety'))
        if same_fs is None:raise RuntimeError(tr('Filesystem de rollback indéterminable : mise à jour annulée par sécurité', 'Rollback filesystem cannot be determined: update cancelled for safety'))
        plan=self.plan_overlay(src,dst,free_bytes=target_free)
        if move_source and self._same_filesystem(src,dst):
            # Move mode: payload and backups are renamed on the game filesystem, so
            # only a safety reserve is consumed (no copy of the payload or of the old files).
            local_backup=same_fs or (not keep_snapshot and self._same_filesystem(dst.parent,dst))
            backup_required=0 if local_backup else (int(plan.get('backup_bytes') or 0)+RESERVE_BYTES if int(plan.get('backup_bytes') or 0) else 0)
            plan.update({'move_source':True,'same_filesystem':bool(same_fs),'required_bytes':RESERVE_BYTES,'target_required_bytes':RESERVE_BYTES,'free_bytes':target_free,'backup_required_bytes':backup_required,'backup_free_bytes':int(backup_free or 0)})
            return plan
        if same_fs:
            plan.update({'same_filesystem':True,'target_required_bytes':int(plan.get('required_bytes') or 0),'backup_required_bytes':0,'backup_free_bytes':target_free});return plan
        target_required=int(plan.get('growth_bytes') or 0)+int(plan.get('largest_file') or 0)+RESERVE_BYTES
        backup_required=(int(plan.get('backup_bytes') or 0)+RESERVE_BYTES) if int(plan.get('backup_bytes') or 0) else 0
        if backup_required and backup_free is None:raise RuntimeError(tr('Espace disque du rollback illisible : mise à jour annulée par sécurité', 'Rollback disk space unreadable: update cancelled for safety'))
        plan.update({'same_filesystem':False,'required_bytes':target_required,'target_required_bytes':target_required,'free_bytes':target_free,'backup_required_bytes':backup_required,'backup_free_bytes':int(backup_free or 0)});return plan

    @staticmethod
    def ensure_space(plan):
        free=int(plan.get('free_bytes') or 0);required=int(plan.get('target_required_bytes') or plan.get('required_bytes') or 0);gib=1024**3
        if free and free<required:raise RuntimeError(tr(f'Espace insuffisant pour une mise à jour avec retour arrière : ~{required/gib:.1f} Go requis, {free/gib:.1f} Go libres sur le disque du jeu', f'Not enough space for a avec retour arrière update: ~{required/gib:.1f} GB needed, {free/gib:.1f} GB free on the game drive'))
        backup_required=int(plan.get('backup_required_bytes') or 0);backup_free=int(plan.get('backup_free_bytes') or 0)
        if backup_required and backup_free and backup_free<backup_required:raise RuntimeError(tr(f'Espace insuffisant pour la sauvegarde de retour arrière : ~{backup_required/gib:.1f} Go requis, {backup_free/gib:.1f} Go libres sur le disque du Catalogue', f'Not enough space for the rollback backup: ~{backup_required/gib:.1f} GB needed, {backup_free/gib:.1f} GB free on the Catalog drive'))
