import asyncio; from ..core.i18n import tr
import json
import re
import time
from pathlib import Path
from .control_operations import ControlOperationsDomain
from . import play_policy
from .control_data import ControlDataDomain
from ..services.pairing_apply import apply_pairing
from ..core.external_metadata_igdb_auth import clean_credential, valid_client_id, valid_client_secret
from ..services.runtime_reconcile import reconcile_runtime
from ..core.redaction import redact_text
from ..core.pairing_forms import pairing_form
from .transfer_events import start_transfer_pump
from ..plugin_shutdown import signal_runtime_stop, shutdown_step
from ..core.runtime_metrics import observed_async
from ..services.linuxrulez_contamination import recover_incomplete_linuxrulez_quarantines


class ControlDomain(ControlOperationsDomain, ControlDataDomain):

  def _maintenance_set(self, **patch):
   """Update the UI-only maintenance progress snapshot.

   The snapshot deliberately contains no path payloads or user secrets. Long work is
   still performed by the existing authoritative methods; this only makes phases
   visible to Gaming Mode and diagnostics.
   """
   lock=getattr(self,'_maintenance_job_lock',None)
   if lock is None:return
   try:
    with lock:
     current=dict(getattr(self,'_maintenance_job',{}) or {})
     current.update(patch)
     try:current['progress']=max(0,min(100,float(current.get('progress') or 0)))
     except (TypeError,ValueError):current['progress']=0
     self._maintenance_job=current
   except Exception:
    pass

  def maintenance_status(self):
   lock=getattr(self,'_maintenance_job_lock',None)
   if lock is None:return {'ok':True,'phase':'idle','kind':'','progress':0}
   try:
    with lock:return {'ok':True,**dict(getattr(self,'_maintenance_job',{}) or {})}
   except Exception:return {'ok':True,'phase':'idle','kind':'','progress':0}

  @staticmethod
  def _extract_secret(text,keys,max_len):
   """Value from a pasted/imported text: JSON object with one of ``keys`` or first line."""
   text=str(text or '').strip();value=''
   try:
    doc=json.loads(text)
    if isinstance(doc,dict):value=next((str(doc[k]) for k in keys if doc.get(k)),'')
    elif isinstance(doc,str):value=doc
   except (json.JSONDecodeError,ValueError):value=text.splitlines()[0] if text else ''
   value=value.strip()
   if not value or len(value)>max_len or any(c in value for c in '\r\n\t\x00'):return ''
   return value

  def _apply_pairing(self,purpose,provider_id,text):
   return apply_pairing(self,purpose,provider_id,text)

  def pairing_start(self,purpose,provider_id=''):
   purpose=str(purpose or '')
   if purpose not in self.PAIRING_PURPOSES:return {'ok':False,'error':tr('Usage inconnu', 'Unknown purpose')}
   if purpose=='itch' and not provider_id:return {'ok':False,'error':tr('Source itch.io requise', 'itch.io source required')}
   p=tuple(self.PAIRING_PURPOSES[purpose]);label,hint=(tr(p[0],p[2]),tr(p[1],p[3])) if len(p)>3 else p[:2]
   try:return self.pairing.start(purpose,label,hint,lambda text:self._apply_pairing(purpose,str(provider_id or ''),text),form=pairing_form(purpose))
   except Exception as e:return {'ok':False,'error':redact_text(e)}

  def phone_download_start(self,provider_id,variant_id,variant,others=()):
   from ..services.phone_download import start
   return start(self,provider_id,variant_id,variant,others=others)
  def phone_download_step(self,values):
   from ..services.phone_download import step
   return step(self,values)

  def pairing_status(self,session_id=''):return self.pairing.status(session_id)

  def pairing_stop(self,session_id=''):
   from ..services.phone_download import close
   close(self);return self.pairing.stop(session_id)

  def installed_state(self,entry,game):from .proton_needed import installed_state;return installed_state(self,entry,game)  # Launcher rewritten, missing Proton fetched
  def restage(self,game):
   """Rewrite every launcher that embeds this game's command (library + catalog shortcut)."""
   if not game:return
   if game.get('adopted_shortcut') or game.get('adopted_external') or game.get('launch_backend')=='steam-shortcut':
    try:self.logs.add('info',f"shortcut-preserved · adopted external shortcut · {game.get('id') or ''}")
    except Exception:pass
    return game
   staged=self.steam.stage(game)
   if staged and game.get('id'):
    patch={'steam_launcher':staged.get('launcher'),'steam_desktop':staged.get('desktop')}
    if isinstance(game.get('onlinefix_profile'),dict):patch['onlinefix_profile']=game.get('onlinefix_profile')
    self.library.merge(game['id'],patch)
    game=self.library.get(game['id']) or game
   cid=game.get('catalog_id');e=self.catalog.get(cid) if cid else None
   if e and e.get('installed_game_id')==game.get('id'):self.steam.catalog_stage(e,game)
   return game

  STARTUP_DEFER_S=60
  async def _after_startup_idle(self):
   """True once Steam's first minute has passed and no game runs; False when GameDeck stops first.

   The self-repair pass (a stat of every install folder, which wakes external disks) and the automatic catalogue
   synchronisation used to start in the first seconds of Steam, and under a game already running. What transfers need at once — moves to recover, qBittorrent, the queue policy — is not delayed."""
   await asyncio.sleep(self.STARTUP_DEFER_S)  # One wake-up for the minute; stop() cancels the task.
   while not self._maintenance_stop.is_set():
    with self._controller_lock:playing=bool(self._active_apps)
    if not playing:return True
    await asyncio.sleep(10)
   return False

  async def start(self):
   # Persist the generation before any heavier startup work. If the process disappears
   # without entering stop(), the next generation can report an unclean restart even
   # though no Python traceback had a chance to reach the normal log.
   health=await asyncio.to_thread(self.runtime_health.start)
   from ..core.install_scope import sweep;await asyncio.to_thread(sweep,self.logs)   # A unit a previous run left must not keep writing in a game's folder
   if health.get('unclean_restart'):
    await asyncio.to_thread(self.logs.add,'warning',f"backend: redémarrage non propre détecté (ancienne version {health.get('previous_version') or '?'}, pid {health.get('previous_pid') or '?'})")
   # A GameDeckApp can be restarted in-process by tests/recovery code. Always reset
   # cooperative cancellation before scheduling background maintenance.
   self._maintenance_stop.clear();self._metadata_cancel.clear();self.downloads.resume_runtime()
   # The plugin bootstrap normally preloads providers so immediate source/catalogue
   # RPCs are useful. If start() is invoked independently, never run filesystem/plugin
   # imports synchronously on Decky's asyncio loop.
   if getattr(self,'_providers_preloaded',False):
    self._providers_preloaded=False
   else:
    await asyncio.to_thread(self.providers.load)
   await asyncio.to_thread(self.logs.add,'info','GameDeck started')
   # One-time/ongoing migration from earlier settings: when the configured
   # external library is online, capture its technical volume identity outside
   # Settings so a future remount at another path can be recognized safely.
   try:
    storage_root=str((await asyncio.to_thread(self.settings.get)).get('install_root') or '').strip()
    if storage_root:
     resolved=await asyncio.to_thread(self.storage.resolve_configured_root)
     if resolved.get('available'):
      await asyncio.to_thread(self.storage.remember_configured_root,resolved.get('path') or storage_root)
   except Exception as ex:
    await asyncio.to_thread(self.logs.add,'warning',f'storage identity: {ex}')
   try:
    rec=await asyncio.to_thread(self.move_manager.recover)
    if rec.get('recovered'):
     await asyncio.to_thread(self.logs.add,'warning',f"moves recovered: {len(rec['recovered'])}")
     # A crash can happen after MoveManager committed the new library path but
     # before app.move_game() remembers its library root. Use the same post-recovery
     # step here and after suspend/resume so update/uninstall sees the moved game.
     await asyncio.to_thread(self._remember_recovered_move_roots,rec)
   except Exception as e:await asyncio.to_thread(self.logs.add,'error',f'move recovery: {e}')
   try:
    qrec=await asyncio.to_thread(recover_incomplete_linuxrulez_quarantines,self)
    if int(qrec.get('restored') or 0) or int(qrec.get('conflicts') or 0):
     await asyncio.to_thread(self.logs.add,'warning',f"linuxrulez quarantine recovery: restored={qrec.get('restored',0)} conflicts={qrec.get('conflicts',0)}")
   except Exception as ex:await asyncio.to_thread(self.logs.add,'warning',f'linuxrulez quarantine recovery: {redact_text(ex)}')
   await asyncio.to_thread(self.qbit_manager.ensure_running)
   async def _queue_policy():
    # qBittorrent can need a moment after a Decky/backend restart. Reconcile stale
    # GameDeck-owned seeds with bounded retries before applying managed queue policy.
    from ..core.torrent_qbit_cleanup import reconcile_finished_torrents
    qclean={'ok':False}
    for delay in (.2,.8,2.0):
     await asyncio.sleep(delay)
     try:qclean=await asyncio.to_thread(reconcile_finished_torrents,self.torrent_pipeline)
     except Exception as ex:qclean={'ok':False,'error':redact_text(ex)}
     if qclean.get('ok'):break
    if int(qclean.get('removed_torrents') or 0) or int(qclean.get('cleaned_jobs') or 0):
     await asyncio.to_thread(self.logs.add,'info',f"startup qBittorrent cleanup: torrents={qclean.get('removed_torrents',0)} jobs={qclean.get('cleaned_jobs',0)}")
    if not qclean.get('ok',True):await asyncio.to_thread(self.logs.add,'warning','startup qBittorrent cleanup incomplet : '+str(qclean.get('error') or 'WebAPI indisponible'))
    try:
     from ..core.staging_release import sweep
     await asyncio.to_thread(sweep,self.torrent_pipeline,True)   # Folders of cancelled transfers still in use at their cancel
    except Exception as ex:await asyncio.to_thread(self.logs.add,'warning',f'staging release: {redact_text(ex)}')
    # Only GameDeck's own qBittorrent is configured automatically; an external
    # instance keeps its queue settings until the user flips the toggle explicitly.
    try:managed=bool(await asyncio.to_thread(self.qbit_manager.is_managed))
    except Exception:managed=False
    if not managed:return
    r=await asyncio.to_thread(self.apply_download_queue_policy)
    if not r.get('ok'):await asyncio.to_thread(self.logs.add,'warning',r.get('error'))
   self._queue_policy_task=asyncio.create_task(_queue_policy(),name='gamedeck-queue-policy')
   async def _self_heal():
    try:
     if not await self._after_startup_idle():return
     r=await reconcile_runtime(self)
     from .ludusavi_sync import soon;soon(self)   # Once at start, Ludusavi follows what was placed before (clients, profiles)
     if any(int(r.get(k) or 0) for k in ('presence_changed','launchers_repaired','artwork_repaired','waiting_launchers_removed')):
      await asyncio.to_thread(self.logs.add,'info',f"self-heal: presence={r.get('presence_changed',0)} launchers={r.get('launchers_repaired',0)} artwork={r.get('artwork_repaired',0)} waiting={r.get('waiting_launchers_removed',0)}")
    except asyncio.CancelledError:raise
    except Exception as ex:await asyncio.to_thread(self.logs.add,'warning',f'self-heal: {ex}')
   self._runtime_reconcile_task=asyncio.create_task(_self_heal(),name='gamedeck-self-heal')
   self._transfer_events_task=start_transfer_pump(self)   # With the sleep guard it holds while data moves
   # Resume an interrupted manual/background sync. Auto-sync itself is throttled so
   # merely closing/reopening the Decky panel never starts a fresh full scan.
   if str(self._catalog_sync_job.get('phase') or '')=='interrupted':
    r=await asyncio.to_thread(self.start_catalog_sync_job,'resume')
    if not r.get('ok'):await asyncio.to_thread(self.logs.add,'warning',f"catalog resume: {r.get('error')}")
   else:
    cinfo=await asyncio.to_thread(self.catalog.info) or {}
    # Parser/identity migrations must rebuild persisted sources once even when the
    # user keeps normal catalogue auto-sync disabled. Otherwise a plugin update can
    # expose a new release parser while the game page keeps an old one-release row.
    if int(cinfo.get('source_model_revision') or 0) < int(self.catalog.SOURCE_MODEL_REVISION):
     r=await asyncio.to_thread(self.start_catalog_sync_job,'source-model-migration')
     if not r.get('ok'):await asyncio.to_thread(self.logs.add,'warning',f"catalog model migration: {r.get('error')}")
    elif (await asyncio.to_thread(self.settings.get)).get('catalog_auto_sync'):
     synced=int(cinfo.get('synced_at') or 0)
     if not synced or time.time()-synced >= 6*3600:
      async def _auto_sync():
       if not await self._after_startup_idle():return
       r=await asyncio.to_thread(self.start_catalog_sync_job,'auto')
       if not r.get('ok'):await asyncio.to_thread(self.logs.add,'warning',f"catalog auto-sync: {r.get('error')}")
      self._startup_sync_task=asyncio.create_task(_auto_sync(),name='gamedeck-startup-sync')
   from .freshness import freshness_loop;self._freshness_task=asyncio.create_task(freshness_loop(self),name='gamedeck-freshness')   # Updates looked for at rest once a day
   if str(self._catalog_enrich_job.get('phase') or '')=='interrupted':
    async def _resume_enrich():
     # Sync has priority because it can replace the rows that need metadata.
     for _ in range(90):
      if self._maintenance_stop.is_set():return
      if not (self._catalog_sync_thread and self._catalog_sync_thread.is_alive()):break
      await asyncio.sleep(1)
     if self._maintenance_stop.is_set():return
     settings=await asyncio.to_thread(self.settings.get)
     if settings.get('catalog_store_enrichment') is False:return
     limit=int(self._catalog_enrich_job.get('limit') or 100)
     r=await asyncio.to_thread(self.start_catalog_enrich_job,limit)
     if not r.get('ok'):await asyncio.to_thread(self.logs.add,'warning',f"catalog enrich resume: {r.get('error')}")
    self._enrich_resume_task=asyncio.create_task(_resume_enrich(),name='gamedeck-enrich-resume')
   if str(self._metadata_job.get('phase') or '')=='interrupted':
    async def _resume_metadata():
     for _ in range(120):
      if self._maintenance_stop.is_set():return
      busy=(self._catalog_sync_thread and self._catalog_sync_thread.is_alive()) or (self._catalog_enrich_thread and self._catalog_enrich_thread.is_alive())
      if not busy:break
      await asyncio.sleep(1)
     if self._maintenance_stop.is_set():return
     limit=int(self._metadata_job.get('limit') or 0)
     r=await asyncio.to_thread(self.start_catalog_auto_match,limit,False)
     if r.get('ok'):
      await asyncio.to_thread(self.logs.add,'info',f"Steam metadata scan resumed after Decky reload: overall={r.get('job',{}).get('overall_done',0)}/{r.get('job',{}).get('overall_total',0)}")
     else:await asyncio.to_thread(self.logs.add,'warning',f"metadata resume: {r.get('error')}")
    self._metadata_resume_task=asyncio.create_task(_resume_metadata(),name='gamedeck-metadata-resume')

  @observed_async('lifecycle.stop_body')
  async def stop(self):
   signal_runtime_stop(self)
   from ..core.catalog_sync_child import stop_children;await shutdown_step('catalog_children_stop',stop_children,self)
   from ..core.install_scope import stop_all;await shutdown_step('install_units_stop',stop_all)   # An installation's own unit does not outlive GameDeck
   modes=getattr(self,'launch_modes',None)
   if modes is not None:await asyncio.gather(modes.stop(),return_exceptions=True)   # What is saved below does not depend on it
   try:await shutdown_step('health_requested',self.runtime_health.stop_requested,'decky-unload')
   except Exception:pass
   try:await shutdown_step('pairing_stop',self.pairing.stop)
   except Exception as exc:await asyncio.to_thread(self.logs.add,'warning',f'arrêt pairing incomplet: {exc}')
   if str(self._metadata_job.get('phase') or '') in {'starting','running','rate_limited'}:
    self._metadata_job.update({'phase':'interrupted','current':tr('Reprise après rechargement Decky', 'Resuming after a Decky reload'),'interrupted_at':int(time.time())})
    try:await shutdown_step('jobs_persist',self._persist_catalog_jobs)
    except Exception:pass
   await shutdown_step('downloads_shutdown',self.downloads.request_shutdown)
   dependency_drain=getattr(getattr(self,'dependencies',None),'drain_commits',None)
   if callable(dependency_drain):await shutdown_step('dependency_commit_drain',dependency_drain)
   try:await shutdown_step('media_flush',self.gsh_media.flush)  # Batched media cache
   except Exception:pass
   for attr in ('_queue_policy_task','_runtime_reconcile_task','_startup_sync_task','_freshness_task','_enrich_resume_task','_metadata_resume_task','_transfer_events_task','_target_smoke_task'):
    task=getattr(self,attr,None)
    if task and not task.done():
     task.cancel()
     try:await task
     except BaseException:pass
    setattr(self,attr,None)
   # Threads may still be inside bounded network/merge work. Do not join those
   # workers, but drain the catalogue's *short* persistent-commit barrier. With the
   # stop event already set, no later worker can enter that barrier and save.
   def _drain_catalog_commit():
    lock=getattr(self.catalog,'commit_lock',None)
    if lock is not None:
     with lock:pass
   await shutdown_step('catalog_commit_drain',_drain_catalog_commit)
   try:await shutdown_step('health_stopped',self.runtime_health.stopped)
   except Exception:pass
   await asyncio.to_thread(self.logs.add,'info','GameDeck stopped')

  def status(self):return {'version':self.VERSION,'home':str(self.home),'os':dict(getattr(self,'platform_info',{}) or {}),'providers':len(self.providers.providers),'runner':self.runners.recommended(),'compat':self.compat.default(),'library':len(self.library.list()),'downloads':len(self.downloads.list()),'download_state_error':getattr(self.downloads,'recovery_error',''),'qbit_last_error':getattr(self.qbit,'last_error',''),'catalog':self.catalog.info(),'history':self.history.stats(),'runtime_health':self.runtime_health.snapshot()}

  async def reconcile_runtime_state(self,limit=60):
   started=int(time.time())
   self._maintenance_set(kind='runtime-reconcile',phase='starting',current=tr('Préparation de la réconciliation', 'Preparing the reconciliation'),progress=0,done=0,total=0,detail='',error='',started_at=started,finished_at=0)
   def progress(**patch):self._maintenance_set(kind='runtime-reconcile',**patch)
   try:
    out=await reconcile_runtime(self,limit=limit,artwork_limit=12,progress_cb=progress)
    self._maintenance_set(kind='runtime-reconcile',phase='done',current=tr('Réconciliation terminée', 'Reconciliation finished'),progress=100,done=int(out.get('checked') or 0),total=int(out.get('checked') or 0),detail=tr(f"{int(out.get('launchers_repaired') or 0)} lanceur(s) · {int(out.get('artwork_repaired') or 0)} image(s)", f"{int(out.get('launchers_repaired') or 0)} launcher(s) · {int(out.get('artwork_repaired') or 0)} image(s)"),error='',finished_at=int(time.time()))
    return out
   except Exception as exc:
    self._maintenance_set(kind='runtime-reconcile',phase='error',current=tr('Réconciliation interrompue', 'Reconciliation interrupted'),detail='',error=redact_text(exc),finished_at=int(time.time()))
    raise

  def configure_qbittorrent(self,patch):
   """Validate an external qBittorrent configuration before persisting it.

   Empty/masked passwords mean "keep the currently stored secret". Managed qBittorrent
   is configured by QbitManager and must not be overwritten through this RPC.
   """
   patch=dict(patch or {})
   current=dict((self.settings.get().get('qbittorrent') or {}))
   if current.get('managed'):
    return {'ok':False,'saved':False,'error':tr('Le téléchargeur est installé par le Catalogue : utiliser Réinitialiser, Démarrer ou Arrêter plutôt que la connexion à un téléchargeur existant', 'The downloader is installed by the Catalog: use Reset, Start or Stop rather than connecting an existing one')}
   candidate={'url':str(patch.get('url') or current.get('url') or '').strip().rstrip('/'),
              'username':str(patch.get('username') if 'username' in patch else current.get('username') or '')}
   candidate['url'],url_error=self.settings._validate_qbit_url(candidate['url'])
   if url_error:
    return {'ok':False,'saved':False,'error':url_error}
   incoming=patch.get('password')
   candidate['password']=str(current.get('password') or '') if incoming in (None,'','********') else str(incoming)
   tested=self.qbit.test_config(candidate,8)
   if not tested.get('ok'):
    return tested
   saved=self.settings.update({'qbittorrent':candidate})
   if isinstance(saved,dict) and saved.get('error'):
    return {'ok':False,'saved':False,'error':saved.get('error'),'webapi':tested.get('webapi')}
   # Drop the cached SID from the previous endpoint/credentials immediately.
   try:
    self.qbit._client=None;self.qbit._key=None
   except Exception as exc:self.logs.add('warning',f'cache qBittorrent non réinitialisé: {exc}')
   return {'ok':True,'saved':True,'webapi':tested.get('webapi'),'url':candidate['url'],'settings':self.settings.public()}

  def update_settings(self,patch):
   patch=patch if isinstance(patch,dict) else {}
   if 'igdb_client_id' in patch:
    raw=patch.get('igdb_client_id')
    if raw not in ('',None,'********'):
     v=clean_credential(raw,max_len=96)
     if not valid_client_id(v):
      return {**self.settings.public(),'error':tr('Client ID Twitch invalide : copier la valeur de Developer Console › Applications › Manage', 'Invalid Twitch Client ID: copy the value from Developer Console › Applications › Manage')}
     patch=dict(patch);patch['igdb_client_id']=v
   if 'igdb_client_secret' in patch:
    raw=patch.get('igdb_client_secret')
    if raw not in ('',None,'********'):
     v=clean_credential(raw,max_len=160)
     if not valid_client_secret(v):
      return {**self.settings.public(),'error':tr('Client Secret Twitch invalide : utiliser le secret de la même application que le Client ID', 'Invalid Twitch Client Secret: use the secret of the same application as the Client ID')}
     patch=dict(patch);patch['igdb_client_secret']=v
   if any(k in patch for k in ('igdb_client_id','igdb_client_secret')):
    try:
     self.external_meta.reset_provider('igdb');self.external_meta.token_path.unlink(missing_ok=True)
    except Exception as exc:self.logs.add('warning',f'reset token IGDB incomplet: {exc}')
   if 'steam_web_api_key' in patch:
    v=str(patch.get('steam_web_api_key') or '').strip()
    if v and v!='********' and not re.fullmatch(r'[0-9A-Fa-f]{32}',v):
     return {**self.settings.public(),'error':tr('Clé Web API Steam attendue : 32 caractères hexadécimaux', 'Steam Web API key expected: 32 hexadecimal characters')}
   if 'saves_sync_dir' in patch:
    err=self.save_sync.validate_destination(patch.get('saves_sync_dir'))
    if err:return {**self.settings.public(),'error':err}
   try:r=self.settings.update(patch)
   except OSError as exc:  # a full or read-only disk: said, not raised; nothing was changed
    return {**self.settings.public(),'error':tr(f'Réglages non enregistrés : le fichier ne peut pas être écrit ({type(exc).__name__}).', f'Settings not saved: the file cannot be written ({type(exc).__name__}).')}
   if 'install_root' in patch and not r.get('error'):
    root=str(patch.get('install_root') or '').strip()
    # Technical mount identity lives in storage-state.json, not Settings: every
    # Settings.DEFAULT key deliberately corresponds to a user-facing UI control.
    self.storage.remember_configured_root(root)
    r=self.settings.public()
   if 'steam_web_api_key' in patch and not r.get('error') and patch.get('steam_web_api_key')!='********':
    # New/removed key: rebuild the exact-name index from the right endpoint next scan.
    try:self.store_metadata.reset_app_index()
    except Exception as ex:self.logs.add('warning',f'index Steam : {ex}')
   if isinstance(r,dict) and r.get('error'):return r
   play_policy.settings_changed(self,patch)   # « While a game runs »: paused or limited, at once
   if 'saves_ludusavi' in (patch or {}):from .ludusavi_sync import soon;soon(self)  # Entries added or taken out at once
   if 'one_download_at_a_time' in (patch or {}):
    q=self.apply_download_queue_policy()
    if isinstance(r,dict) and not q.get('ok'):r={**r,'warning':q.get('error')}
   return r

  def apply_download_queue_policy(self):
   """Steam downloads one game at a time; qBittorrent's own queue does the same."""
   one=bool(self.settings.get().get('one_download_at_a_time',True))
   # A torrent without a source must not hold the single slot for ever (a stalled repack kept the next game queued).
   prefs={'queueing_enabled':True,'max_active_downloads':1,'max_active_torrents':-1,'max_active_uploads':-1,'dont_count_slow_torrents':True,
          'slow_torrent_dl_rate_threshold':8,'slow_torrent_ul_rate_threshold':8,'slow_torrent_inactive_timer':120} if one else {'queueing_enabled':False}
   try:
    self.qbit.client().set_preferences(prefs);return {'ok':True,'one_download_at_a_time':one}
   except Exception as e:
    return {'ok':False,'error':tr('file d’attente du téléchargeur non appliquée : ', 'downloader queue not applied: ')+redact_text(e)}

  def update_window_open(self,now=None):
   """Steam-like 'only auto-update between X and Y'. '' = always; 'A-B' in hours."""
   raw=str(self.settings.get().get('update_window') or '').strip()
   if not raw:return True
   try:
    a,b=(int(x) for x in raw.split('-',1))
    if not (0<=a<=23 and 0<=b<=24):return True
   except (ValueError,TypeError):return True
   h=(now if now is not None else time.localtime()).tm_hour
   return a<=h<b if a<b else (h>=a or h<b)


