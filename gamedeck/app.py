import asyncio; from .core.i18n import tr
import threading
import hashlib
import os
import json
import io
import zipfile
import urllib.parse
from .core.store import JsonStore
from .core.secure_fetch_dirs import configure_download_dir
from .core.save_sync import SaveSync
from .core import windows_deps
from .core.pairing import PairingService
from .core.state_backup import StateBackup
import re
import time
import shutil
import subprocess
from pathlib import Path
from .core.library import Library
from .core.downloads import DownloadManager
from .core.installer import Installer
from .core.diagnostics import Diagnostics
from .core.runners import RunnerManager, find_executable
from .core.steam import SteamIntegration
from .core.compat import CompatibilityManager
from .core.settings import Settings
from .core.wine import WineRunner
from .core.lutris import LutrisIntegration
from .core.artwork import ArtworkManager
from .core.launch import Launcher
from .core.logs import LogBuffer
from .core.first_run import FirstRun
from .core.qbit_service import QbitService
from .core.catalog import CatalogService, normalize_title
from .core.catalog_watch import CatalogAvailabilityWatch
from .core.storage import StorageService
from .core.extras import CatalogExtras
from .core.store_metadata import SteamStoreMetadata
from .core.steamgriddb import SteamGridDBService;from .core.steam_store_capsules import SteamStoreCapsules
from .core.steam_news import SteamNewsService
from .core.torrent_pipeline import TorrentPipeline
from .providers.manager import ProviderManager
from .core.safety import validate_install_root, safe_id
from .core.qbit_manager import QbitManager
from .core.aria2_manager import Aria2Manager
from .core.target_smoke import TargetSmoke
from .core.history import EventHistory
from .core.library_manager import LibraryManager
from .core.move_manager import MoveManager
from .core.dependencies import DependencyManager
from .core.provider_registry import ProviderRegistry
from .core.steam_native import match_catalog, detect_version, _path as shortcut_path, adopted_game_id, choose_install_root, is_launcher_executable
from .core.user_context import UserContext
from .core.versioning import compare_versions
from .core.platform_info import detect_platform
from .core.runtime_health import RuntimeHealth, sweep_stale_temps
from .core.gsh_media_cache import GameSourceHubMediaCache
from .core.certification import CertificationManager
from .core.steam_catalog_population import SteamCatalogPopulation

from .domains import ControlDomain, CatalogDomain, MetadataDomain, InstallationDomain, BackupDomain, UpdateDomain, DiagnosticsDomain, CertificationDomain

class GameDeckApp(ControlDomain, CatalogDomain, MetadataDomain, InstallationDomain, BackupDomain, UpdateDomain, DiagnosticsDomain, CertificationDomain):
 VERSION = "2.2.0-rc942"
 SEARCH_CONCURRENCY = 4
 SEARCH_PROVIDER_TIMEOUT = 25.0
 SEARCH_GLOBAL_TIMEOUT = 35.0
 def __init__(self,settings_dir,runtime_dir,home):
  self.settings_dir,self.runtime_dir,self.home=settings_dir,runtime_dir,home
  self.platform_info=detect_platform()
  self.user=UserContext(home).activate()
  settings_dir.mkdir(parents=True,exist_ok=True);runtime_dir.mkdir(parents=True,exist_ok=True)
  configure_download_dir(Path(runtime_dir)/'catalog-cache');from .core.legacy_runtime import retire;retire(runtime_dir)  # Large catalogue spools on disk, not tmpfs · an earlier generation's games.json set aside
  self.logs=LogBuffer(path=Path(settings_dir)/'logs'/'gamedeck.log')  # Survives reloads
  self.runtime_health=RuntimeHealth(settings_dir,self.VERSION);sweep_stale_temps(settings_dir,self.logs)
  self.settings=Settings(settings_dir/'settings.json',validator=lambda k,v:validate_install_root(v,home) if k in ('install_root','saves_sync_dir') else '')
  self.library=Library(settings_dir/'library.json',home)
  self.aria2_manager=Aria2Manager(home,self.logs,self.user)
  self.download_root=home/'Games/GameDeck/Downloads';self.downloads=DownloadManager(settings_dir/'downloads.json',self.download_root,self.aria2_manager.binary,self.user,self.logs)
  self.providers=ProviderManager(settings_dir,home,self.logs,self.user);self.compat=CompatibilityManager(home);self.runners=RunnerManager(home,self.compat)
  self.steam=SteamIntegration(settings_dir,home,self.compat,self.user)
  self.installer=Installer(home,self.library,self.downloads,self.steam,settings_dir,self.settings,self.logs,self.compat,self.user)
  self.wine=WineRunner(home,self.user);self.lutris=LutrisIntegration(self.user);self.artwork=ArtworkManager(settings_dir/'artwork');self.gsh_media=GameSourceHubMediaCache(settings_dir/'gsh-media-cache.json',self.logs)
  self.launcher=Launcher(home,self.logs,self.compat,self.user);self.first_run=FirstRun(self);self.qbit=QbitService(self.settings,self.download_root);self.diagnostics=Diagnostics();self.target_smoke=TargetSmoke(self);self.certification=CertificationManager(settings_dir,self.VERSION,self.logs);self.downloads.certification_run_id_cb=self.certification.current_id
  self.catalog=CatalogService(settings_dir/'catalog.json',self.providers,self.library,self.logs);self.catalog_watch=CatalogAvailabilityWatch(settings_dir/'catalog-watch.json');self.storage=StorageService(home,self.settings,self.user);self.installer.storage=self.storage
  self.providers.catalog_info=self.catalog.info;self.providers.catalog=self.catalog
  self._discovery_install_lock=threading.Lock()
  self.steam_catalog_population=SteamCatalogPopulation(settings_dir/'steam-catalog-population.json',self.catalog,self.logs)
  self.catalog.install_state_hook=self.installed_state  # Steam Jouer after background installs ; The Proton a game's fix needs
  self.extras=CatalogExtras(settings_dir/'catalog-extras.json',self.catalog,self.providers,self.library,self.logs,self.user,self.storage);self.store_metadata=SteamStoreMetadata(self.catalog,self.logs);self.store_metadata.web_api_key=lambda:self.settings.get().get('steam_web_api_key','');self.steamgriddb=SteamGridDBService(self.settings,self.logs);self.steam_news=SteamNewsService(self.logs);self.steam_capsules=SteamStoreCapsules(runtime_dir/'steam-store-capsules.json',self.logs)
  from .core.external_metadata import ExternalMetadata
  self.external_meta=ExternalMetadata(settings_dir,self.settings,SteamStoreMetadata._score,self.logs)
  self._metadata_job={'phase':'idle','total':0,'done':0,'overall_total':0,'overall_done':0,'matched':0,'artwork':0,'artwork_missing':0,'review':0,'failed':0,'rate_limited':0,'failure_reasons':{},'current':'','updated_ids':[]};self._metadata_thread=None;self._metadata_cancel=threading.Event();self._metadata_shutdown=threading.Event()
  # Long Steam-catalog maintenance must never monopolise Decky's RPC event loop.
  # Manual sync/enrichment are background threads with cheap in-memory status RPCs.
  self._catalog_job_lock=threading.RLock()
  # Check-then-start of the three catalogue maintenance jobs must be atomic: the start
  # RPCs run in worker threads, so two quick taps could otherwise launch two writers.
  self._catalog_start_lock=threading.RLock()
  # One lightweight, pollable status for long non-destructive maintenance
  # actions (catalog cleanup / local reconciliation). This gives Gaming Mode a real
  # phase + progress bar instead of an opaque blocking spinner. Nothing in this
  # state is authoritative; it is diagnostic/UI-only and safe to lose on reload.
  self._maintenance_job_lock=threading.RLock()
  self._maintenance_job={'phase':'idle','kind':'','current':'','progress':0,'done':0,'total':0,'detail':'','error':'','started_at':0,'finished_at':0}
  self._catalog_job_store=JsonStore(settings_dir/'catalog-jobs.json',{})
  persisted=self._catalog_job_store.load() or {}
  from .domains.catalog_jobs import _redact_job_value
  sanitized_persisted=_redact_job_value(persisted)
  if sanitized_persisted != persisted:self._catalog_job_store.save(sanitized_persisted)
  persisted=sanitized_persisted
  legacy_delta=list((((persisted.get('sync') or {}).get('result') or {}).get('steam_changed_ids') or []));self._catalog_sync_changed_ids=list(persisted.get('steam_delta') or legacy_delta)
  persisted_metadata=dict(persisted.get('metadata') or {})
  if persisted_metadata:
   base=dict(self._metadata_job);base.update(persisted_metadata);self._metadata_job=base
  if str(self._metadata_job.get('phase') or '') in {'starting','running','rate_limited'}:
   self._metadata_job.update({'phase':'interrupted','current':tr('Reprise après rechargement Decky', 'Resuming after a Decky reload'),'error':'','interrupted_at':int(time.time())})
  self._catalog_sync_job=dict(persisted.get('sync') or {'phase':'idle','done':0,'total':0,'current':'','rows':0,'games':0,'result':None,'error':''});self._catalog_sync_thread=None
  self._catalog_enrich_job=dict(persisted.get('enrich') or {'phase':'idle','done':0,'total':0,'current':'','enriched':0,'failed':0,'skipped':0,'result':None,'error':''});self._catalog_enrich_thread=None
  self._source_refresh_job=dict(persisted.get('source') or {'phase':'idle','provider':'','current':'','provider_phase':'','bytes_done':0,'bytes_total':0,'items_done':0,'items_total':0,'rows':0,'games':0,'result':None,'error':''});self._source_refresh_thread=None
  try:self._persist_catalog_jobs()
  except Exception:pass
  # Decky can unload/recreate a plugin UI/backend. Preserve the last job instead of
  # presenting a fake 0% scan. An interrupted sync is resumed from the backend start.
  if str(self._catalog_sync_job.get('phase') or '') in {'starting','syncing','providers','merge','catalog','updates'}:
   self._catalog_sync_job.update({'phase':'interrupted','current':tr('Reprise après rechargement Decky', 'Resuming after a Decky reload'),'error':''})
  if str(self._catalog_enrich_job.get('phase') or '') in {'starting','running'}:
   self._catalog_enrich_job.update({'phase':'interrupted','current':tr('Interrompu par rechargement Decky', 'Interrupted by a Decky reload'),'error':tr('Relance manuelle requise', 'Manual restart required')})
  if str(self._source_refresh_job.get('phase') or '') in {'starting','provider','grouping','merge'}:
   self._source_refresh_job.update({'phase':'interrupted','current':tr('Interrompu par rechargement Decky', 'Interrupted by a Decky reload'),'error':tr('Relance manuelle requise', 'Manual restart required')})
  self.torrent_pipeline=TorrentPipeline(settings_dir/'torrent-jobs.json',home,self.qbit,self.installer,self.library,self.launcher,self.compat,self.settings,self.logs,self.catalog,self.user)
  from .core.debrid import Debrid,DebridStore;self.debrid=Debrid(DebridStore(settings_dir),log=lambda level,text:self.logs.add(level,text));self.torrent_pipeline.debrid=self.debrid   # Off without the user's key
  self.installer.update_safety=self.torrent_pipeline.update_safety;from .core.adopted_update import read_launched_versions;read_launched_versions(self.torrent_pipeline,self.library.list())   # A version Steam does not launch is not said
  self.torrent_pipeline.certification_run_id_cb=self.certification.current_id
  self.qbit.pipeline=self.torrent_pipeline  # manual magnets become tracked, installable jobs
  self.qbit_manager=QbitManager(home,self.settings,self.torrent_pipeline.root,self.logs,self.user)
  self.history=EventHistory(settings_dir/'history.json')
  self.library_manager=LibraryManager(settings_dir/'library-ui.json',self.catalog,self.library)
  self.move_manager=MoveManager(settings_dir,home,self.library,self.restage,self.logs,self.user,self.storage)
  self.save_sync=SaveSync(home,self.settings,self.extras,self.catalog,self.logs,self.user)
  self.dependencies=DependencyManager(home,settings_dir,self.compat,self.qbit_manager,self.aria2_manager,self.logs,self.user,self.platform_info)
  self.launcher.ensure_bubblewrap_cb=self.dependencies.ensure_bubblewrap
  self.launcher.ensure_private_display_cb=self.dependencies.ensure_private_display
  self.torrent_pipeline.ensure_archive_tool_cb=self.dependencies.ensure_seven_zip
  self.provider_registry=ProviderRegistry(settings_dir,self.providers,self.logs)
  self._active_apps=set();self._controller_lock=threading.Lock()
  # Torrents paused for a game session are persisted: an earlier version kept them in memory only,
  # so a Decky restart/crash during a game left them paused forever.
  self._play_pause_store=JsonStore(settings_dir/'play-paused-torrents.json',[])
  try:self._paused_for_play={str(x) for x in (self._play_pause_store.load() or []) if x}
  except Exception:self._paused_for_play=set()
  # Torrents queued while a game runs are added to qBittorrent already paused.
  self.torrent_pipeline.hold_new_cb=self._hold_new_torrents
  self.torrent_pipeline.on_held_cb=self._on_torrent_held;self.torrent_pipeline.event_history=self.history   # an update's end, in the history
  self.pairing=PairingService(self.logs,home)
  self.state_backup=StateBackup(home,settings_dir,self.logs,self.user)
  # Cooperative stop shared by every long catalogue/metadata maintenance lane.
  # Daemon threads cannot be force-killed safely; they must observe this event before
  # expensive phases and, critically, before final persistent writes.
  self._maintenance_stop=threading.Event()
  self.catalog.cancel_event=self._maintenance_stop;self.catalog.deferred_metadata_busy=lambda:bool(self._active_apps)  # No catalogue write of pending metadata while a game runs
  self._queue_policy_task=None
  self._runtime_reconcile_task=None
  self._enrich_resume_task=None
 PAIRING_PURPOSES={'steamgriddb':('Clé SteamGridDB','Coller la clé API SteamGridDB','SteamGridDB key','Paste your SteamGridDB API key'),
                   'itch':('Clé API itch.io','Coller la clé API itch.io','itch.io API key','Paste your itch.io API key'),
                   'registry':('Registre de providers','{"url":"https://…","key_id":"…","public_key":"…"}','Provider registry','{"url":"https://…","key_id":"…","public_key":"…"}'),
                   'magnet':('Lien magnet','magnet:?xt=urn:btih:…','Magnet link','magnet:?xt=urn:btih:…'),
                   'source_url':('Adresse de la source','https://… (ou JSON {"name":…,"url":…,"type":…})','Source address','https://… (or JSON {"name":…,"url":…,"type":…})'),
                   'qbittorrent':('qBittorrent WebUI','http://127.0.0.1:8080 (ou JSON {"url":…,"username":…,"password":…})','qBittorrent WebUI','http://127.0.0.1:8080 (or JSON {"url":…,"username":…,"password":…})'),
                   'steam_store_url':('Page Steam du jeu','Partager la page du jeu depuis l’app Steam ou coller son lien','Steam page of the game','Share the game page from the Steam app or paste its link'),
                   'text':('Texte','Écrire ou coller le texte','Text','Type or paste the text'),
                   'igdb':('IGDB (Twitch)','{"client_id":"…","client_secret":"…"} depuis la même app dev.twitch.tv/console › Applications › Manage','IGDB (Twitch)','{"client_id":"…","client_secret":"…"} from the same app dev.twitch.tv/console › Applications › Manage'),
                   'steam_web_api':('Clé Web API Steam','Clé de steamcommunity.com/dev/apikey (32 caractères)','Steam Web API key','Key from steamcommunity.com/dev/apikey (32 characters)'),
                   'debrid':('Service debrid','Clé API TorBox ou Real-Debrid','Debrid service','TorBox or Real-Debrid API key'),
                   'plugin_update':('Dépôt des mises à jour','https://github.com/propriétaire/GameDeck ou https://forge.example/moi/GameDeck','Update repository','https://github.com/owner/GameDeck or https://forge.example/me/GameDeck')}
 # ------------------------------------------------ saves (Steam Cloud-like)
 # ------------------------------------- Windows prerequisites (first launch)


















 SCAN_MEMORY_TTL=7*24*3600
 ARTWORK_RETRY_TTL=6*3600





















