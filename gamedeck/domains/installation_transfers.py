from pathlib import Path
import time
from ..core.managed_downloads import managed_download_ids
from ..core.redaction import redact_text
from ..core.catalog_common import release_matches_game
from ..core.i18n import tr, shown_rows


class InstallationTransfersDomain:

  def move_game(self,game_id,target_root):
   g=self.library.get(game_id)
   if not g:return {'ok':False,'error':tr('Jeu introuvable', 'Game not found')}
   from ..core.game_busy import busy_answer;busy=busy_answer(self,g,'de déplacer ses fichiers')
   if busy:return busy
   # A queued/running update or repair still targets the old folder: moving now would
   # make it write into a directory that is about to disappear.
   terminal={'installed','done','completed','error','failed','cancelled','canceled','removed','torrent-error'}
   for j in self.torrent_pipeline.store.load() or []:
    if str(j.get('status') or '') in terminal:continue
    if j.get('update_target_game_id')==game_id or (g.get('install_dir') and j.get('update_target_dir')==g.get('install_dir')):
     return {'ok':False,'error':tr('Une mise à jour/réparation est en cours pour ce jeu : déplacement refusé', 'An update/repair is in progress for this game: move refused')}
   r=self.move_manager.move(game_id,target_root)
   if r.get('ok') and r.get('moved'):
    # The destination becomes a GameDeck library immediately. Without this an earlier version
    # could move successfully, then refuse a later update/uninstall as "outside".
    moved_path=str(r.get('path') or '')
    if moved_path:
     rr=self.installer.remember_root(Path(moved_path).expanduser().parent)
     if not rr.get('ok'):
      r={**r,'warning':rr.get('error') or tr('Nouvelle bibliothèque non mémorisée', 'New library not remembered')}
    # Update snapshots restore into the folder they were taken from: obsolete now.
    try:self.torrent_pipeline.clear_update_snapshots(game_id)
    except Exception as ex:self.logs.add('warning',f'purge sauvegardes MAJ après déplacement {game_id}: {redact_text(ex)}')
    fresh=self.library.get(game_id);cid=fresh.get('catalog_id') if fresh else ''
    if cid:
     # MoveManager already restaged the exact updated library entry transactionally.
     # Persist only the derived catalog state here: a second Steam stage after commit
     # could fail and make a successful move look failed to the caller.
     self.catalog.mark_installed(cid,fresh)
   self.history.add('move',status='ok' if r.get('ok') else 'error',catalog_id=g.get('catalog_id') or '',game_id=game_id,title=g.get('title'),detail=r.get('error') or (f"{r.get('old_path')} → {r.get('path')}" if r.get('moved') else 'Déjà au bon endroit'))
   return r

  def torrent_jobs(self):
   # The trace lives in a bounded per-job JSONL file. Never ship those 80
   # diagnostic rows through the high-frequency RPC, but keep a truthful count for UI /
   # support surfaces (including jobs created after, not only legacy inline traces).
   count=getattr(self.torrent_pipeline,'install_trace_count',None)
   out=[]
   # A direct job's speed lives in its current HTTP download; the jobs
   # list said « dlspeed 0 » at every reading while the job went 2 → 20 %. The live figures are joined here too.
   children={str(d.get('id') or ''):d for d in (self.downloads.list() or []) if isinstance(d,dict)} if getattr(self,'downloads',None) else {}
   for r in (self.torrent_pipeline.list(True) or []):
    if not isinstance(r,dict):out.append(r);continue
    clean={k:v for k,v in r.items() if k!='install_trace'}
    child=children.get(str(r.get('current_download_id') or '')) if r.get('type')=='direct' else None
    for field in ('dlspeed','eta','downloaded','size','last_progress_at'):
     if child and child.get(field) not in (None,''):clean[field]=child.get(field)
    if r.get('display_title'):clean.update(title=r['display_title'],payload_title=r.get('title'))
    clean['install_trace_count']=count(r.get('id'),r) if callable(count) else len(r.get('install_trace') or [])
    out.append(clean)
   return shown_rows(out)  # Each message in the language of the screen, the stored one unchanged

  def steam_downloads_feed(self):
   """Compact controller/UI feed for the Steam Downloads page.

   qBittorrent remains the source of truth. This only normalizes GameDeck jobs
   for rendering next to Steam's own downloads; it never mutates Steam's queue.
   """
   torrents=list(self.torrent_pipeline.list(True) or [])
   direct=list(self.downloads.list() or [])
   # Polled every 0.9–2.5 s on the Downloads page: fetch only the rows referenced by a
   # transfer (O(1) cached get) instead of copying the whole catalogue on every poll.
   wanted={str(r.get('catalog_id')) for r in torrents+direct if r.get('catalog_id')}
   library=getattr(self,'library',None)
   if library:wanted.update(str(g.get('catalog_id')) for g in library.list() if g.get('catalog_id'))
   get_many=getattr(self.catalog,'get_many',None)
   if callable(get_many):
    catalog=get_many(wanted)
   else:
    getter=getattr(self.catalog,'get',None)
    if callable(getter):catalog={cid:row for cid in wanted for row in [getter(cid)] if row}
    else:catalog={str(g.get('id')):g for g in self.catalog.list(True)}
   items=[]
   active_states={'queued','downloading','paused','ready','installing','needs-selection',
                  'awaiting-finalize','installer-launched','torrent-error','verifying'}
   # Keep recent failures visible long enough for the game page / Downloads page to
   # explain what happened and offer a retry.  Formerly a direct HTTP failure
   # disappeared from the unified feed immediately, which looked like "nothing happened".
   now=int(time.time());recent_error_states={'error','failed'};error_visibility=2*60*60
   def visible(row):
    status=str(row.get('status') or '')
    if status in active_states:return True
    return status in recent_error_states and now-int(row.get('created_at') or now)<=error_visibility
   def decorate(row,kind):
    cid=str(row.get('catalog_id') or '')
    g=catalog.get(cid) if cid else None
    art=dict((g or {}).get('artwork') or {})
    payload_title=str(row.get('title') or row.get('name') or '').strip()
    title=(g or {}).get('title') or payload_title or 'GameDeck'
    mismatch=bool(g and payload_title and not release_matches_game(g,{'title':payload_title,**{k:row.get(k) for k in ('steam_appid','store_appid','canonical_game_id','catalog_identity','identity_ambiguous')}}))
    return {
     **{k:v for k,v in row.items() if k!='install_trace'},  # Trace stays in diagnostics
     'kind':kind,'title':title,'payload_title':payload_title,'identity_mismatch':mismatch,'catalog_id':cid or row.get('catalog_id'),
     'steam_appid':(g or {}).get('steam_appid'),'store_appid':(g or {}).get('store_appid'),
     'artwork':art,'catalog_installed':bool((g or {}).get('installed')),
    }
   managed_ids=managed_download_ids(torrents,direct,getattr(self.torrent_pipeline,'root',None))
   direct_by_id={str(r.get('id') or ''):r for r in direct if r.get('id')}
   for row in torrents:
    if visible(row):
     rendered=dict(row)
     # High-level direct jobs own installation/multipart state; DownloadManager owns
     # byte-level HTTP telemetry. Merge only live metrics so the fiche shows actual
     # throughput/ETA without rendering the child as a duplicate transfer card.
     if row.get('type')=='direct' and row.get('current_download_id'):
      child=direct_by_id.get(str(row.get('current_download_id') or '')) or {}
      for field in ('dlspeed','eta','size','downloaded','progress_indeterminate','continued_from','continue_refused','transport_engine','transport_fallback','transport_fallback_reason','last_progress_at','attempt_url','resolved_url','http_status','content_type','content_length','aria_exit_code','aria_exit_reason','aria_output_tail','failure_kind','failure_stage','failure_detail','network_host','os_errno','diagnostic_stage'):
       if child.get(field) not in (None,''):rendered[field]=child.get(field)
     items.append(decorate(rendered,'direct' if row.get('type')=='direct' else 'torrent'))
   for row in direct:
    # A direct archive has one high-level GameDeck job plus one transient HTTP
    # DownloadManager row. Render only the high-level job to avoid duplicate cards.
    if str(row.get('id') or '') in managed_ids:continue
    if visible(row):
     items.append(decorate(row,'http'))
   def key(x):
    state=str(x.get('status') or '')
    priority={'installing':0,'ready':1,'downloading':2,'queued':3,'paused':4,'verifying':5}.get(state,9)
    return (priority,-int(x.get('created_at') or 0))
   items.sort(key=key)
   total_speed=sum(max(0,int(x.get('dlspeed') or 0)) for x in items if x.get('status')=='downloading')
   total_up=sum(int(x.get('upspeed') or 0) for x in items)
   from ..core.download_sections import sections
   extra=sections(self,torrents,catalog) if library else {'completed':[],'updates':[]}
   return shown_rows({'ok':True,'items':items,'total_speed':total_speed,'total_up':total_up,'count':len(items),**extra})  # also for the push

  def torrent_analyze(self,job_id):return self.torrent_pipeline.analyze(job_id)

  def torrent_pause(self,job_id):return self.torrent_pipeline.pause(job_id)

  def torrent_resume(self,job_id):return self.torrent_pipeline.resume(job_id)

  def torrent_cancel(self,job_id,delete_files=False):
   # An update the player cancels is set aside for that version (core/update_decline) — Forza's,
   # cancelled, was offered again everywhere and started again by each automatic update. A trial's and a
   # repair's are not; an install has no version to set aside.
   job=self.torrent_pipeline.get(job_id,False) or {}
   result=self.torrent_pipeline.cancel(job_id,delete_files)
   if isinstance(result,dict) and result.get('ok') and isinstance(job,dict) and job.get('status')!='installed' and not job.get('repair_mode') and job.get('trial') is not True:
    try:
     from ..core.update_decline import remember_cancelled_update
     entry=self.catalog.get(job.get('catalog_id')) if job.get('catalog_id') else None
     aside=remember_cancelled_update(self.library,{**job,'update_to_version':job.get('version')},(entry or {}).get('update_version') or '',self.catalog)
     if aside:self.logs.add('info',f"mise à jour écartée après annulation : {job.get('title') or job_id} {aside['version']}")
    except Exception as exc:self.logs.add('warning',f'update set aside {job_id}: {redact_text(exc)}')
   return result

  def _torrent_result(self,job_id,result):
   if result.get('ok') and result.get('game'):
    j=self.torrent_pipeline.get(job_id,False) or {}
    cid=j.get('catalog_id')
    if cid:self.catalog.mark_installed(cid,result['game'])
   return result

  def torrent_install(self,job_id,candidate='',runner='auto',compat_tool=''):
   return self._torrent_result(job_id,self.torrent_pipeline.install(job_id,candidate,runner,compat_tool))

  def torrent_finalize(self,job_id,candidate='',runner=''):
   return self._torrent_result(job_id,self.torrent_pipeline.finalize(job_id,candidate,runner))

