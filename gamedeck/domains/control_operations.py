from pathlib import Path
from ..core.operation_transfers import transfer_operations
from ..core.redaction import redact_text
from .crash_assist import track_session_duration, apply_crash_assist
from ..core.i18n import tr, shown_rows
from .transfer_events import wake_transfer_pump
from . import play_policy


class ControlOperationsDomain:

  def _hold_new_torrents(self):
   if not self.settings.get().get('pause_downloads_while_playing'):return False
   with self._controller_lock:return bool(self._active_apps)

  def _game_files_busy(self,game):
   with self._controller_lock:active=set(self._active_apps)
   if not active:return False
   try:aid=int((game or {}).get('steam_appid') or 0)
   except (TypeError,ValueError):aid=0
   return not aid or aid in active

  def _on_torrent_held(self,job_id):
   self._paused_for_play.add(str(job_id));self._save_play_paused()

  def move_cancel(self,job_id):return self.move_manager.cancel(str(job_id or '').removeprefix('move:'))

  def controller_state(self):
   with self._controller_lock:
    return {'ok':True,'game_active':bool(self._active_apps),'active_app_ids':sorted(self._active_apps),'paused_for_play':sorted(self._paused_for_play)}

  def catalog_session_event(self,app_id,running):
   # Keep CatalogService playtime bookkeeping and add living-room transfer policy.
   try:app_id=int(app_id)
   except (TypeError,ValueError):return {**self.controller_state(),'ok':False,'error':tr('app_id invalide', 'invalid app_id')}
   running=bool(running);generic_seconds=track_session_duration(self,app_id,running)
   modes=getattr(self,'launch_modes',None)
   cancelled=bool(not running and modes is not None and modes.sessions.cancelled_for_app(app_id))
   r=self.catalog.session_event(app_id,running,cancelled=True) if cancelled else self.catalog.session_event(app_id,running)
   with self._controller_lock:
    was=bool(self._active_apps)
    if running:self._active_apps.add(int(app_id))
    else:self._active_apps.discard(int(app_id))
    now=bool(self._active_apps)
   self._apply_play_transition(was,now)
   # A copy just before the game starts and just after it ends (saves_session_backup), two seconds of wait at most.
   from ..core.session_saves import around_session,enabled as session_copies
   around=around_session(self,app_id,running,r)
   if around is not None and isinstance(r,dict):r={**r,'saves_backup':around}
   if not running and isinstance(r,dict) and r.get('state')=='stopped' and not session_copies(self.settings.get()) and self.settings.get().get('saves_auto_backup',True):
    try:
     g=self.catalog.by_appid(app_id)
     if g and self.extras.config(g['id']).get('save_path'):
      from ..core.session_saves import bounded;cid=g['id']   # two seconds at most, then on behind: the crash window and the achievements waited for the zip
      b=bounded(lambda:self.save_sync.backup(cid,reason='fin de session'),on_late=lambda:self.logs.add('info',f'saves {cid}: copie « fin de session » longue, poursuivie en arrière-plan'))
      if isinstance(r,dict):r={**r,'saves_backup':b}
    except Exception as e:self.logs.add('warning',f'sauvegarde auto fin de session: {redact_text(e)}')
   r=apply_crash_assist(self,app_id,running,r,generic_seconds)
   if not running:from .ludusavi_sync import soon;soon(self)  # The prefix exists once the game has run
   from .achievement_sessions import after_session;r=after_session(self,app_id,running,r);from ..core.last_session import note;note(self,app_id,running,r)   # What the session unlocked, read once it ended; then the session itself, for the game's page
   # Controller state is supplemental. Keep the catalog result authoritative for
   # overlapping keys (notably ok=False/ignored=True for native Steam games that
   # are intentionally tracked for pause policy but absent from the GameDeck catalog).
   state=self.controller_state()
   return {**state,**r} if isinstance(r,dict) else state

  def _apply_play_transition(self,was,now):
   if was!=now:wake_transfer_pump(self)  # The transfer push changes pace at once (two minutes in game, back at the end)
   play_policy.transition(self,was,now)   # pause or speed limit while a game runs
   from ..core.process_priority import set_game_running;set_game_running(now)   # 7-Zip on four threads while a game runs

  def reconcile_running_apps(self,app_ids):
   # Steam's running list repairs missed lifetime events. Keep the exact AppID set
   # in sync as well as the none/some state: a missed A->B transition must never leave
   # file-safety checks believing A is active while B is actually running.
   try:ids={int(x) for x in (app_ids or []) if int(x)>0}
   except (TypeError,ValueError):return {**self.controller_state(),'ok':False,'error':'app_ids invalides'}
   with self._controller_lock:
    previous=set(self._active_apps);was=bool(previous);changed=ids!=previous;state_changed=bool(ids)!=was
    if changed:self._active_apps.clear();self._active_apps.update(ids)
   if changed:
    self.logs.add('info',f"état de jeu resynchronisé avec Steam : {','.join(map(str,sorted(ids))) if ids else 'aucun jeu'}")
    if state_changed:self._apply_play_transition(was,bool(ids))
   return {**self.controller_state(),'changed':changed,'state_changed':state_changed}

  def _save_play_paused(self):
   try:self._play_pause_store.save(sorted(self._paused_for_play))
   except Exception as ex:self.logs.add('warning',f'état pause-en-jeu non sauvegardé : {redact_text(ex)}')

  def _resume_play_paused(self):
   known={str(j.get('id')) for j in self.torrent_pipeline.store.load() or []}
   for jid in list(self._paused_for_play):
    if jid not in known:self._paused_for_play.discard(jid);continue
    rr=self.torrent_pipeline.resume(jid)
    if rr.get('ok'):self._paused_for_play.discard(jid)
   self._save_play_paused()

  def torrent_pause_user(self,job_id):
   # A user decision always wins over the automatic "pause while playing" policy.
   self._paused_for_play.discard(str(job_id));self._save_play_paused()
   return self.torrent_pause(job_id)

  def torrent_resume_user(self,job_id):
   self._paused_for_play.discard(str(job_id));self._save_play_paused()
   return self.torrent_resume(job_id)

  def operation_center(self):
   items=transfer_operations(self.torrent_pipeline.list(True),self.downloads.list())
   for row in self.move_manager.journal.load() or []:
    items.append({'id':'move:'+str(row.get('id')),'kind':'move','title':row.get('title') or row.get('game_id') or tr('Déplacement', 'Move'),'status':'cancelling' if row.get('cancel_requested') else (row.get('phase') or 'copying'),'progress':int(row.get('progress') or 0),'detail':f"{row.get('source','')} → {row.get('dest','')}",'can_cancel':(row.get('phase') or 'copying')=='copying' and not row.get('cancel_requested')})
   for kind,mgr in (('qbit-install',self.qbit_manager),('aria2-install',self.aria2_manager)):
    try:st=mgr.status();job=st.get('job') or {};phase=str(job.get('phase') or 'idle')
    except Exception:continue
    if phase not in {'idle','done','error'}:
     items.append({'id':kind,'kind':'dependency','title':'qBittorrent' if kind.startswith('qbit') else 'aria2c','status':phase,'progress':int(job.get('progress') or 0),'detail':job.get('error') or ''})
   try:
    depjobs=self.dependencies.jobs().get('jobs') or {}
    labels={'butler':'itch.io butler','proton-ge':'GE-Proton','proton-ge-10':'GE-Proton 10','proton-umu-10':'UMU-Proton 10','umu':'UMU','gogdl':'GOGDL','wine':'Wine','flatpak':'Flatpak','proton-cachyos':'Proton-CachyOS'}
    for dep_id,job in depjobs.items():
     if dep_id in {'qbittorrent','aria2c'}:continue
     job=job or {};phase=str(job.get('phase') or 'idle')
     if phase in {'starting','installing','download','verify','configure','start'}:
      items.append({'id':'dependency:'+str(dep_id),'kind':'dependency','title':labels.get(dep_id,dep_id),'status':phase,'progress':int(job.get('progress') or 0),'detail':job.get('error') or ''})
   except Exception:pass
   try:
    lr=dict(getattr(self,'_linuxrulez_cleanup_runtime',{}) or {});phase=str(lr.get('phase') or 'idle')
    if phase not in {'idle','done','error'}:
     items.append({'id':'linuxrulez-cleanup:'+str(lr.get('catalog_id') or ''),'kind':'maintenance','title':tr('Réparation LinuxRuleZ', 'LinuxRuleZ repair'),'status':phase,'progress':int(lr.get('progress') or 0),'detail':str(lr.get('current') or ''),'can_cancel':False})
   except Exception:pass
   try:
    us=self.update_safety_status();active=int(us.get('active_transactions') or 0)
    if active:
     items.append({'id':'updates:active','kind':'update','title':tr('Mise à jour transactionnelle', 'Transactional update'),'status':'applying','progress':0,'indeterminate':True,'detail':tr(f'{active} transaction(s) active(s)', f'{active} active transaction(s)')})
   except Exception:pass
   try:
    mj=self.maintenance_status();phase=str(mj.get('phase') or 'idle')
    if phase not in {'idle','done','error'}:
     labels={'catalog-cleanup':tr('Nettoyage du catalogue', 'Catalogue cleanup'),'runtime-reconcile':tr('Réconciliation locale', 'Local reconciliation'),'state-backup':tr('Sauvegarde du Catalogue', 'Catalog backup'),'state-restore':tr('Restauration du Catalogue', 'Catalog restore')}
     items.append({'id':'maintenance:'+str(mj.get('kind') or 'task'),'kind':'maintenance','title':labels.get(str(mj.get('kind') or ''),tr('Maintenance du Catalogue','Catalog maintenance')),'status':phase,'progress':int(float(mj.get('progress') or 0)),'detail':str(mj.get('current') or mj.get('detail') or '')[:240]})
   except Exception:pass
   return {'ok':True,'items':shown_rows(items),'count':len(items),**self.controller_state()}

  def _remember_recovered_move_roots(self,recovery):
   for gid in (recovery or {}).get('recovered') or []:
    game=self.library.get(gid) or {};install_dir=str(game.get('install_dir') or '')
    if not install_dir or game.get('adopted_shortcut') or game.get('adopted_external'):continue
    rr=self.installer.remember_root(Path(install_dir).expanduser().parent)
    if not rr.get('ok'):self.logs.add('warning',f"move root recovery {gid}: {rr.get('error')}")

  def recover_after_resume(self):
   out={'ok':True}
   from ..core.network_wait import wake;wake()   # A download waiting for the network looks at it now
   try:
    out['moves']=self.move_manager.recover();self._remember_recovered_move_roots(out['moves'])
   except Exception as e:out['moves']={'ok':False,'error':redact_text(e)};out['ok']=False
   try:out['qbit']=self.qbit_manager.ensure_running()
   except Exception as e:out['qbit']={'ok':False,'error':redact_text(e)};out['ok']=False
   try:out['torrent_jobs']=len(self.torrent_pipeline.list(True))
   except Exception as e:out['torrent_error']=redact_text(e);out['ok']=False
   try:
    with self._controller_lock:idle=not self._active_apps
    if idle:out.update(play_policy.after_play(self))   # Also a limit set by a game that ended while GameDeck was stopped
   except Exception as e:out['play_resume_error']=redact_text(e)
   return out

