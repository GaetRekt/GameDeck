"""Transfer queue/polling/control behavior for :class:`TorrentPipeline`."""
import hashlib
import os
import re
import shutil
import signal
import time
import urllib.parse
import uuid
from pathlib import Path
from .safety import is_within, safe_filename
from .steam import clean_title
from .torrent_shared import TERMINAL_STATES, TRANSFER_STATES, _slim, enqueue_lock; from .torrent_payload_state import active_transfer, reusable_payload
from .torrent_direct import TorrentDirectMixin; from .qbit_absent import reply as qbit_absent_reply
from .torrent_control import TorrentControlMixin; from . import qbit_silent
from .transport_uri import is_http_torrent_url, is_https_torrent_url, torrent_btih, torrent_persistent_identity
from .redaction import redact_text; from .game_language_preference import torrent_language;from .i18n import tr;from . import debrid_lane;from .debrid import wanted as debrid_wanted
class TorrentTransferMixin(TorrentControlMixin, TorrentDirectMixin):
    @staticmethod
    def _recipe(item):
        r = item.get('install') if isinstance(item.get('install'), dict) else item.get('install_recipe') if isinstance(item.get('install_recipe'), dict) else {}
        kind = str(r.get('kind') or 'auto')
        entry = str(r.get('entry') or '')
        runner = str(r.get('runner') or item.get('runner') or 'auto')
        if kind not in {'auto', 'portable', 'archive', 'windows-installer', 'linux-installer', 'script', 'manual'}:
            kind = 'auto'
        if runner not in {'auto', 'native', 'wine', 'proton', 'umu'}:
            runner = 'auto'
        norm = entry.replace('\\', '/')
        if entry and ('..' in Path(norm).parts or norm.startswith('/') or re.match(r'^[A-Za-z]:', norm)):
            entry = ''
        return {'kind': kind, 'entry': entry, 'runner': runner, 'umu_gameid': str(r.get('umu_gameid') or item.get('umu_gameid') or '')[:128], 'store': str(r.get('store') or item.get('store') or '')[:64], 'origin_source': str(r.get('origin_source') or item.get('origin_source') or item.get('source_name') or '')[:128]}
    @staticmethod
    def _valid_magnet(uri):
        try:
            q = urllib.parse.parse_qs(urllib.parse.urlparse(uri).query)
            for v in q.get('xt') or []:
                low = v.lower()
                if low.startswith('urn:btih:'):
                    h = v.split(':', 2)[-1].strip()
                    if re.fullmatch(r'[0-9A-Fa-f]{40}', h) or re.fullmatch(r'[A-Za-z2-7]{32}', h):
                        return True
                elif low.startswith('urn:btmh:'):  # BitTorrent v2 (multihash sha2-256)
                    if re.fullmatch(r'1220[0-9a-f]{64}', low.split(':', 2)[-1].strip()):
                        return True
        except Exception:
            pass
        return False
    def enqueue(self, item):
        uri = str(item.get('uri') or item.get('url') or '').strip()
        if uri.lower().startswith('magnet:'):
            if not self._valid_magnet(uri):
                return {'ok': False, 'error': 'Invalid magnet URI'}
        elif is_http_torrent_url(uri):
            return {'ok': False, 'error': tr('URL .torrent en HTTP refusée : HTTPS requis (intégrité du torrent)', '.torrent URL over HTTP refused: HTTPS needed (torrent integrity)')}
        elif not is_https_torrent_url(uri):
            # P0 transport invariant: provider metadata can be wrong or malicious.
            return {'ok': False, 'error': tr('Le téléchargeur refuse ce lien : un lien magnet ou une adresse HTTPS de .torrent est nécessaire', 'The downloader refuses this link: a magnet link or an HTTPS .torrent address is needed')}
        if item.get('install_root') and not item.get('update_mode'):   # validate the chosen drive now, not after a multi-GB download
            from .safety import validate_install_root
            err = validate_install_root(str(item.get('install_root')), self.installer.home)
            if err:
                return {'ok': False, 'error': tr(f'Emplacement d’installation refusé : {err}', f'Install location refused: {err}')}
        descriptor_payload=None;descriptor_name='';descriptor_sha='';debrid=debrid_wanted(self,item,uri)   # The debrid service asked in the background (debrid_lane)
        if is_https_torrent_url(uri):
            # Never let qBittorrent fetch remote .torrent URLs itself. GameDeck's
            try:
                from .secure_fetch import fetch_bytes
                descriptor_payload,_=fetch_bytes(uri,headers={'User-Agent':'GameDeck/2.2'},timeout=30,max_bytes=16*1024*1024)
                if len(descriptor_payload)<8 or not descriptor_payload.startswith(b'd'):
                    raise RuntimeError(tr('Réponse .torrent invalide (descripteur bencode attendu)', 'Invalid .torrent answer (bencode descriptor expected)'))
                descriptor_sha=hashlib.sha256(descriptor_payload).hexdigest()
                descriptor_name=safe_filename(Path(urllib.parse.unquote(urllib.parse.urlsplit(uri).path)).name or 'download.torrent')
                uri_id='torrent-file:sha256:'+descriptor_sha
            except Exception as exc:
                return {'ok':False,'error':tr('Téléchargement du descripteur .torrent : ', 'Download of the .torrent descriptor: ')+redact_text(exc)}
        else:
            uri_id=torrent_persistent_identity(uri)
        with enqueue_lock(self):
            return self._enqueue_torrent_reserved(item,uri,uri_id,descriptor_payload,descriptor_name,descriptor_sha,debrid)
    def _enqueue_torrent_reserved(self,item,uri,uri_id,descriptor_payload=None,descriptor_name='',descriptor_sha='',debrid=''):
        btih=torrent_btih(uri);catalog_source=str(item.get('catalog_source_id') or '');source_id=str(item.get('id') or '');match=lambda x:x.get('uri')==uri_id or (item.get('catalog_id') and x.get('catalog_id')==item.get('catalog_id') and ((catalog_source and x.get('catalog_source_id')==catalog_source) or (source_id and x.get('source_id')==source_id) or (btih and torrent_btih(x.get('hash') or '')==btih)))
        reusable = reusable_payload(self, match)
        if reusable:
            self._trace_install(reusable['id'], 'payload-reused', 'Payload déjà présent dans le staging : téléchargement évité', staging_dir=reusable.get('save_path') or '', torrent_hash=btih[:12])
            return {'ok': True, 'queued': True, 'already': True, 'reused_payload': True, 'torrent_job': reusable, 'job_id': reusable['id']}
        active = active_transfer(self,match)
        if active:
            return {'ok': True, 'queued': True, 'already': True, 'torrent_job': active, 'job_id': active['id']}
        jid = str(uuid.uuid4())
        tag = 'gamedeck_' + jid.replace('-', '')
        save = self.root / jid
        self._ensure_dir(save)
        held = self._hold_new() if not debrid else False   # asked of the service first: held (or not) when qBittorrent takes it
        try:
            if descriptor_payload is not None:self.qbit.client().add_torrent_bytes(descriptor_payload,save,descriptor_name or 'download.torrent',tag,**({'paused':True} if held else {}))
            elif not debrid:   # asked of the debrid service first: nothing to qBittorrent yet (debrid_lane)
                self.qbit.client().add_url(uri, save, tag, **({'paused': True} if held else {}))
        except Exception as e:
            shutil.rmtree(save, ignore_errors=True); err=redact_text(e)
            return qbit_absent_reply(self) or {'ok': False, 'error': 'qBittorrent : '+err+(tr(' — ajout refusé/conflit ; vérifier si ce torrent est déjà présent dans Téléchargements', ' — add refused/conflict; check whether this torrent is already in Downloads') if '409' in err or 'conflict' in err.casefold() else tr(' — la source fournit un fichier .torrent invalide ; choisir une autre version', ' — the source supplies an invalid .torrent file; choose another version') if 'corrompu' in err or 'corrupt' in err.casefold() else tr(' — le configurer dans Catalogue › Paramètres › Téléchargements torrent', ' — set it up in Catalog › Settings › Torrent downloads'))}
        job = {'id': jid, 'title': clean_title(item.get('title') or item.get('id') or 'Torrent'), 'display_title':item.get('display_title'), 'provider': item.get('provider'),
               'source_id': item.get('id'), 'catalog_id': item.get('catalog_id'), 'catalog_provider': item.get('catalog_provider'),
               'catalog_source_id': item.get('catalog_source_id'), 'version': item.get('version'), 'artwork': item.get('artwork'),
               'description': item.get('description'), 'auto_install_requested': item.get('auto_install_requested') is True, 'origin_source': item.get('origin_source') or item.get('source_name'), 'coop': item.get('coop'), 'multiplayer': item.get('multiplayer'), 'status': 'queued', 'progress': 0, 'type': 'torrent', 'uri': uri_id,
               'transport': item.get('transport') or ('magnet' if uri.startswith('magnet:') else 'torrent-url'), 'tag': tag, 'hash': '', **{k:item[k] for k in ('release_id','canonical_game_id','installer_hints','release_installer_hints','source_identity','content_kind','automatic_update','trial') if item.get(k)},
               'save_path': str(save), 'content_path': '', 'dlspeed': 0, 'eta': 0, 'created_at': int(time.time()), 'last_progress_at': int(time.time()), 'last_seen_at': 0, 'recipe': self._recipe(item),
               'update_mode': bool(item.get('update_mode')), 'update_target_game_id': item.get('update_target_game_id'),
               'update_target_dir': item.get('update_target_dir'), 'update_from_version': item.get('update_from_version'),
               'adopted_external_update': bool(item.get('adopted_external_update')),
               'repair_mode': bool(item.get('repair_mode')),
               'install_root': str(item.get('install_root') or ''), 'folder_choice': str(item.get('folder_choice') or ''), 'install_title': str(item.get('install_title') or ''),
               'operation': 'repair' if item.get('repair_mode') else ('update' if item.get('update_mode') else 'install'),
               **({'descriptor_sha256':descriptor_sha} if descriptor_sha else {})}
        if debrid:job.update(debrid_lane.deferred_fields(debrid,uri))
        if held:job['held_for_play'] = True
        try:
            cb=getattr(self,'certification_run_id_cb',None);rid=str(cb() or '') if callable(cb) else ''
            if rid:job['cert_run_id']=rid[:120]
        except Exception:pass
        self.store.mutate(lambda rows: rows.append(job))
        self._log('info', f'torrent queued {jid}: {job["title"]}');debrid and debrid_lane.check_later(self,jid)
        if held:self._notify_held(jid)
        return {'ok': True, 'queued': True, 'torrent_job': job, 'job_id': jid, **({'held_for_play': True} if held else {}), **({'debrid': debrid} if debrid else {})}
    def _hold_new(self):
        try:return bool(self.hold_new_cb and self.hold_new_cb())
        except Exception:return False
    def _notify_held(self, jid):
        try:
            if self.on_held_cb:self.on_held_cb(jid)
        except Exception as e:self._log('error', f'hold-for-play {jid}: {e}')
    def enqueue_file(self, path, item=None):
        """Queue a user-selected local .torrent without exposing its path to qBittorrent.
        The descriptor is bounded, read once, uploaded through WebAPI and represented
        by a SHA-256 identity in the persistent job store.
        """
        item=dict(item or {})
        p=Path(str(path or '')).expanduser()
        try:
            if p.is_symlink() or not p.is_file() or p.suffix.lower()!='.torrent':
                return {'ok':False,'error':tr('Fichier .torrent invalide', 'Invalid .torrent file')}
            size=p.stat().st_size
            if size<=0 or size>16*1024*1024:return {'ok':False,'error':tr('Fichier .torrent vide ou trop volumineux', 'Empty or too large .torrent file')}
            from .user_context import active
            from .user_io import safe_read_bytes
            payload=safe_read_bytes(p,ctx=active(),max_bytes=16*1024*1024)
        except OSError as e:return {'ok':False,'error':tr('Lecture .torrent impossible : ', 'Cannot read the .torrent: ')+redact_text(e)}
        digest=hashlib.sha256(payload).hexdigest();uri='torrent-file:sha256:'+digest
        with enqueue_lock(self):return self._enqueue_file_reserved(p,item,payload,digest,uri)
    def _enqueue_file_reserved(self,p,item,payload,digest,uri):
        active=active_transfer(self,lambda x:x.get('uri')==uri)
        if active:return {'ok':True,'queued':True,'already':True,'torrent_job':active,'job_id':active['id']}
        jid=str(uuid.uuid4());tag='gamedeck_'+jid.replace('-','');save=self.root/jid;self._ensure_dir(save)
        held=self._hold_new()
        try:self.qbit.client().add_torrent_bytes(payload,save,p.name,tag,**({'paused':True} if held else {}))
        except Exception as e:
            shutil.rmtree(save,ignore_errors=True);err=redact_text(e)
            return qbit_absent_reply(self) or {'ok':False,'error':'qBittorrent : '+err+(tr(' — fichier .torrent invalide ; choisir un autre fichier', ' — invalid .torrent file; choose another file') if 'corrompu' in err or 'corrupt' in err.casefold() else tr(' — le configurer dans Catalogue › Paramètres › Téléchargements torrent', ' — set it up in Catalog › Settings › Torrent downloads'))}
        job={'id':jid,'title':clean_title(item.get('title') or p.stem or 'Torrent manuel'),'provider':item.get('provider') or 'manual',
             'source_id':item.get('id'),'catalog_id':item.get('catalog_id'),'catalog_provider':item.get('catalog_provider'),
             'catalog_source_id':item.get('catalog_source_id'),'version':item.get('version'),'artwork':item.get('artwork'),
             'description':item.get('description'),'status':'queued','progress':0,'type':'torrent','uri':uri,
             'transport':'torrent-file','tag':tag,'hash':'','save_path':str(save),'content_path':'','dlspeed':0,'eta':0, **{k:item[k] for k in ('release_id','canonical_game_id','installer_hints','release_installer_hints','source_identity','content_kind','automatic_update','trial') if item.get(k)},
             'created_at':int(time.time()),'last_progress_at':int(time.time()),'last_seen_at':0,'recipe':self._recipe(item),
             'update_mode':False,'repair_mode':False,'operation':'install','descriptor_sha256':digest}
        if held:job['held_for_play']=True
        self.store.mutate(lambda rows: rows.append(job));self._log('info',f'torrent file queued {jid}: {job["title"]}')
        if held:self._notify_held(jid)
        return {'ok':True,'queued':True,'torrent_job':job,'job_id':jid,**({'held_for_play':True} if held else {})}
    def _transfer_status(self, t):
        progress = round(float(t.get('progress') or 0) * 100, 1)
        left = t.get('amount_left')
        state = str(t.get('state') or '')
        if state in self.ERROR_STATES:
            return 'torrent-error'
        if state in self.COMPLETE_STATES or (left is not None and int(left) == 0 and progress >= 99.9):
            return 'ready'
        if state in self.PAUSED_STATES:
            return 'paused'
        return 'downloading'
    def refresh(self):
        rows = self.store.load();debrid_lane.resume(self, rows)   # A line still asking the debrid service after a reload
        if not any(j.get('type')=='torrent' and j.get('status') in TRANSFER_STATES for j in rows):
            return rows  # direct HTTP jobs are owned by DownloadManager, not qBittorrent
        try:
            all_info = self.qbit.client().info();qbit_silent.answered(self)
        except Exception as e:
            return qbit_silent.unreachable(self, rows, e)
        by_tag = {}
        for t in all_info:
            for tag in str(t.get('tags') or '').split(','):
                if tag.strip():
                    by_tag[tag.strip()] = t
        updates={};missing={};now=int(time.time())
        for j in rows:
            if j.get('type')!='torrent' or j.get('status') not in TRANSFER_STATES or (j.get('local_payload_recovered') and j.get('status') in {'ready','needs-selection'}) or j.get('debrid_check'):
                continue  # direct HTTP/post-download, recovered local payloads, a line asking the debrid service: GameDeck's
            t=by_tag.get(j.get('tag'))
            if not t:
                anchor=int(j.get('last_seen_at') or j.get('created_at') or now)   # qBittorrent's startup grace; after two minutes a missing tag is an orphan
                if now-anchor>=120:
                    missing[j['id']]={'status':'torrent-error','qbit_missing':True,'dlspeed':0,'upspeed':0,'eta':0,
                                      'error':tr('Torrent absent du téléchargeur — relancer le téléchargement depuis la fiche du jeu', 'Torrent missing from the downloader — start the download again from the game details')}
                continue
            updates[j['id']]={'hash':t.get('hash') or j.get('hash'),'name':t.get('name') or j.get('name'),
                              'progress':round(float(t.get('progress') or 0)*100,1),'state':str(t.get('state') or ''),
                              'dlspeed':int(t.get('dlspeed') or 0),'upspeed':int(t.get('upspeed') or 0),'eta':int(t.get('eta') or 0),
                              'size':int((t.get('size') if int(t.get('size') or 0)>0 else t.get('total_size')) or 0),'total_size':int(t.get('total_size') or 0),  'amount_left':int(t.get('amount_left') or 0),  # Of the files kept
                              'downloaded':int(t.get('downloaded') or 0),'num_seeds':int(t.get('num_seeds') or 0),
                              'num_leechs':int(t.get('num_leechs') or 0),'availability':float(t.get('availability') or 0),
                              'time_active':int(t.get('time_active') or 0),'last_activity':int(t.get('last_activity') or 0),
                              'content_path':t.get('content_path') or j.get('content_path') or '',
                              'save_path':t.get('save_path') or j.get('save_path'),'status':self._transfer_status(t),**torrent_language(self,j,t)}
        if not missing and all(now-int(j.get('last_seen_at') or 0)<30 and j.get('last_progress_at') and not j.get('qbit_missing') and not j.get('qbit_silent') and all(j.get(k)==v for k,v in updates[j['id']].items())
                               for j in rows if j.get('id') in updates):return rows   # Nothing seen has changed: the whole file is not rewritten at each tick, last_seen_at at most every 30 s
        def fn(data):
            for j in data:
                if j.get('type')!='torrent' or j.get('status') not in TRANSFER_STATES:continue
                p=updates.get(j.get('id'))
                if p:
                    old_progress=float(j.get('progress') or 0);new_progress=float(p.get('progress') or 0);seen=int(time.time())
                    p['last_seen_at']=seen;p['qbit_missing']=False
                    if j.get('qbit_missing'):p['error']=''
                    if j.get('qbit_silent'):p.update(qbit_silent=False,install_message='')
                    if new_progress>old_progress+0.01:p['last_progress_at']=seen
                    elif not j.get('last_progress_at'):p['last_progress_at']=int(j.get('created_at') or seen)
                    j.update(p)
                elif j.get('id') in missing:j.update(missing[j['id']])
            return data  # What was just written: no third reading of the file at each tick.
        return self.store.mutate(fn)
