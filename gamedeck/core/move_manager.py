import os
import shutil
import threading
import time
import uuid
from pathlib import Path

from .store import JsonStore
from .safety import validate_install_root, is_within
from .steam_native import unsafe_install_root
from .move_delete import MoveVolumeOffline, require_online, remove_tree
from .redaction import redact_text
from .move_recover import recover_moves
from .i18n import tr
class MoveCancelled(RuntimeError):
    pass


class MoveManager:
    """Transactional move for GameDeck-owned installations.

    Source is kept until destination copy + library update + Steam restage succeed.
    A tiny journal lets startup recover a move interrupted after the destination was
    materialised but before the source was deleted.
    """
    def __init__(self, settings_dir, home, library, restage_cb, logs=None, user_context=None, storage=None):
        self.home = Path(home)
        self.library = library
        self.restage_cb = restage_cb
        self.logs = logs
        self.user = user_context
        self.storage = storage
        self.journal = JsonStore(Path(settings_dir)/'move-journal.json', [], records=True)
        self._cancel = {}; self._state_lock = threading.RLock()
        self._active_moves = set()
        self._recover_lock = threading.Lock()

    def _mark_active(self, jid, cancel):
        with self._state_lock:
            self._active_moves.add(str(jid))
            self._cancel[str(jid)] = cancel

    def _mark_inactive(self, jid):
        with self._state_lock:
            self._active_moves.discard(str(jid))
            self._cancel.pop(str(jid), None)

    def _is_active(self, jid):
        with self._state_lock:
            return str(jid) in self._active_moves

    def cancel(self, jid):
        """Request cancellation of a move that is still copying. After the copy the
        library/Steam commit is short and must not be interrupted halfway."""
        with self._state_lock:
            ev = self._cancel.get(str(jid))
        row = next((x for x in self.journal.load() or [] if str(x.get('id')) == str(jid)), None)
        if ev is None or not row:
            return {'ok': False, 'error': tr('Déplacement introuvable ou déjà terminé', 'Move not found or already finished')}
        if row.get('phase') != 'copying':
            return {'ok': False, 'error': tr('Copie terminée : finalisation en cours, annulation impossible', 'Copy finished: finishing, it can no longer be cancelled')}
        if row.get('cancel_requested'):
            return {'ok': True, 'cancelling': True}
        ev.set()
        row['cancel_requested']=True;row['cancel_requested_at']=int(time.time())
        def mark(rows): rows[:] = [dict(row) if str(x.get('id')) == str(jid) else x for x in rows]
        self.journal.mutate(mark)
        return {'ok': True, 'cancelling': True}
    def _log(self, level, msg):
        if self.logs: self.logs.add(level, redact_text(msg))
    CHUNKED_MIN = 256 * 1024 * 1024
    CHUNK = 64 * 1024 * 1024
    @staticmethod
    def _copytree(src, dst, row=None, progress_cb=None, cancel=None, user_context=None):
        from .move_copy import copytree
        return copytree(MoveManager, MoveCancelled, src, dst, row, progress_cb, cancel, user_context)
    @staticmethod
    def _tree_stats(root):
        from .move_copy import tree_stats
        return tree_stats(root)
    def _restore_source(self, game_id, game, src):
        from .move_copy import restore_library_source
        return restore_library_source(self,game_id,game,src)
    def _set_journal(self, row):
        def mut(rows):
            rows[:] = [x for x in rows if x.get('id') != row.get('id')]
            rows.append(dict(row))
        self.journal.mutate(mut)

    def _drop_journal(self, jid):
        self.journal.mutate(lambda rows: rows.__setitem__(slice(None), [x for x in rows if x.get('id') != jid]))
    def recover(self):
        return recover_moves(self)
    def move(self, game_id, target_root):
        game=self.library.get(game_id)
        if not game:return {'ok':False,'error':tr('Jeu introuvable', 'Game not found')}
        if game.get('adopted_shortcut') or game.get('adopted_external'):
            return {'ok':False,'error':tr('Installation adoptée : déplacer le jeu hors du Catalogue, puis actualiser son raccourci Steam.', 'Adopted installation: move the game out of the Catalog, then refresh its Steam shortcut.')}
        raw=str(game.get('install_dir') or '')
        if not raw:return {'ok':False,'error':tr('Dossier d’installation inconnu', 'Unknown install folder')}
        src=Path(raw).expanduser()
        if self.storage is not None and not self.storage.external_path_available(src):
            return {'ok':False,'error':tr('Volume source externe indisponible : reconnecter le disque avant le déplacement', 'External source volume unavailable: reconnect the drive before the move'),'offline':True}
        if not src.is_dir():return {'ok':False,'error':tr('Dossier source introuvable', 'Source folder not found')}
        target_root=Path(str(target_root or '')).expanduser()
        err=validate_install_root(str(target_root),self.home)
        if err:return {'ok':False,'error':err}
        if unsafe_install_root(target_root,self.home):
            return {'ok':False,'error':tr('Destination dangereuse : choisir un sous-dossier dédié aux jeux', 'Unsafe destination: choose a subfolder set aside for games')}
        if self.storage is not None and not self.storage.external_path_available(target_root):
            return {'ok':False,'error':tr('Destination externe indisponible : reconnecter le disque avant le déplacement', 'External destination unavailable: reconnect the drive before the move')}
        if self.user:self.user.ensure_dir(target_root)
        else:target_root.mkdir(parents=True,exist_ok=True)
        dest=target_root/src.name
        try:
            if src.resolve()==dest.resolve():return {'ok':True,'already':True,'path':str(src)}
            if is_within(dest,src,allow_equal=True) or is_within(src,dest,allow_equal=True):
                return {'ok':False,'error':tr('La source et la destination ne peuvent pas être imbriquées', 'The source and the destination cannot be nested')}
        except Exception as exc:return {'ok':False,'error':tr('Chemin source/destination invalide : ', 'Invalid source/destination path: ')+redact_text(exc)}
        if dest.exists():return {'ok':False,'error':tr('Le dossier de destination existe déjà', 'The destination folder already exists')}
        sf,sb,sl=self._tree_stats(src)
        try: free=shutil.disk_usage(target_root).free
        except OSError as e:return {'ok':False,'error':'Espace disque destination illisible : '+redact_text(e)}
        reserve=max(64*1024*1024,int(sb*0.01));required=sb+reserve
        if free<required:
            return {'ok':False,'error':tr(f'Espace insuffisant : {free} octets libres, {required} requis', f'Not enough space: {free} bytes free, {required} needed'),'free_bytes':free,'required_bytes':required,'source_bytes':sb}
        jid=str(uuid.uuid4()); row={'id':jid,'game_id':game_id,'source':str(src),'dest':str(dest),'phase':'copying','ts':int(time.time()),'source_bytes':sb,'copied_bytes':0,'progress':0,'title':game.get('title') or game_id}
        self._log('info', f"[move:{jid}] plan · game={game_id!r} source={str(src)!r} destination={str(dest)!r} files={sf} bytes={sb} symlinks={sl} free={free} required={required}")
        cancel=threading.Event()
        self._mark_active(jid, cancel)  # active before journal: resume recovery cannot race it
        self._set_journal(row)
        try:
            self._copytree(src,dest,row,self._set_journal,cancel,self.user)
            self._log('info', f"[move:{jid}] copy-done · source={str(src)!r} destination={str(dest)!r} copied_bytes={int(row.get('copied_bytes') or sb)}")
            df,db,dl=self._tree_stats(dest)
            if (sf,sb,sl)!=(df,db,dl):raise RuntimeError(tr(f'Vérification copie échouée ({sf}/{sb}/{sl} != {df}/{db}/{dl})', f'Copy check failed ({sf}/{sb}/{sl} != {df}/{db}/{dl})'))
            self._log('info', f"[move:{jid}] verify-ok · files={df} bytes={db} symlinks={dl}")
            require_online(self.storage,src,dest)
            old_exe=Path(str(game.get('executable') or '')) if game.get('executable') else None
            new_exe=''
            if old_exe:
                try:new_exe=str(dest/old_exe.resolve().relative_to(src.resolve()))
                except Exception:new_exe=str(dest/old_exe.name)
                if not Path(new_exe).is_file():raise RuntimeError(tr('Le lanceur n’existe pas dans la copie', 'The launcher is missing from the copy'))
            patch={'install_dir':str(dest)}
            if new_exe:patch['executable']=new_exe
            for k in ('prefix','wrapper_dir'):
                v=game.get(k)
                if v:
                    try:
                        p=Path(str(v)).expanduser();rel=p.relative_to(src);patch[k]=str(dest/rel)
                    except ValueError:pass
            if game.get('launch_modes') is not None:
                from .launch_mode_plan_refresh import rebind_owned_modes
                patch['launch_modes']=rebind_owned_modes(game,{**game,**patch},{'install_dir','prefix'})
            row['phase']='copied';self._set_journal(row)
            mr=self.library.merge(game_id,patch)
            if not mr.get('ok'):raise RuntimeError(mr.get('error') or tr('Mise à jour bibliothèque impossible', 'Library update impossible'))
            self._log('info', f"[move:{jid}] library-commit · install_dir={str(dest)!r} executable={str(new_exe or game.get('executable') or '')!r}")
            row['phase']='library-updated';self._set_journal(row)
            try:self.restage_cb(self.library.get(game_id))
            except Exception as e:
                try:self._restore_source(game_id,game,src)
                except Exception as rollback:
                    self._log('error',f'move rollback {game_id}: {redact_text(rollback)}')
                    return {'ok':False,'error':tr('Restage Steam après déplacement : ', 'Steam restage after the move: ')+redact_text(e),'rolled_back':False,'recovery_pending':True,'rollback_error':redact_text(rollback)}
                if remove_tree(self.storage,dest,ignore_errors=True):self._drop_journal(jid)
                return {'ok':False,'error':tr('Restage Steam après déplacement : ', 'Steam restage after the move: ')+redact_text(e),'rolled_back':True}
            row['phase']='restaged'; self._set_journal(row)
            self._log('info', f"[move:{jid}] steam-restage-ok · destination={str(dest)!r}")
            try:
                require_online(self.storage,src,dest);remove_tree(self.storage,src)
                self._log('info', f"[move:{jid}] source-cleanup-ok · removed={str(src)!r}")
            except MoveVolumeOffline as e:
                return {'ok':False,'error':redact_text(e),'offline':True,'recovery_pending':True,'path':str(dest)}
            except Exception as e:
                self._drop_journal(jid);return {'ok':True,'moved':True,'path':str(dest),'warning':tr('Ancien dossier conservé : ', 'Old folder kept: ')+redact_text(e)}
            self._drop_journal(jid)
            self._log('info', f"[move:{jid}] complete · old_path={str(src)!r} path={str(dest)!r} files={df} bytes={db} symlinks={dl}")
            return {'ok':True,'moved':True,'path':str(dest),'old_path':str(src),'files':df,'bytes':db,'symlinks':dl,'game':self.library.get(game_id)}
        except Exception as e:
            self._log('error', f"[move:{jid}] error · source={str(src)!r} destination={str(dest)!r} detail={redact_text(e)}")
            # Destination is ours only if the library definitely does not point at it.
            # If rollback cannot be proven, preserve both copies + journal for recovery.
            preserve=False;rollback_error=''
            try:
                current=self.library.get(game_id)
                if current and Path(str(current.get('install_dir') or '')).resolve()==dest.resolve():self._restore_source(game_id,game,src)
            except Exception as rollback:
                preserve=True;rollback_error=redact_text(rollback);self._log('error',f'move rollback {game_id}: {redact_text(rollback)}')
            if not preserve and remove_tree(self.storage,dest,ignore_errors=True):self._drop_journal(jid)
            elif not preserve:preserve=True;rollback_error=tr('Destination indisponible : nettoyage différé', 'Destination unavailable: cleanup postponed')
            return {'ok':False,'error':redact_text(e),'rolled_back':not preserve,**({'recovery_pending':True,'rollback_error':rollback_error} if preserve else {}),**({'cancelled':True} if isinstance(e,MoveCancelled) else {})}
        finally:
            self._mark_inactive(jid)
