"""Direct HTTPS / multipart transfer lane for :class:`TorrentPipeline`."""
import asyncio
import threading
import time
import urllib.parse
from pathlib import Path
from .torrent_direct_resume import cleanup_legacy_direct_subdirs, completed_direct_path, discard_invalid_completed
from .torrent_direct_retry import RETRY_DELAYS, cancelled, http_resilient
from .torrent_direct_hold import holding, settle, started_while_held
from .download_other_mirror import keep_or_remove
from .torrent_direct_lock import acquire_direct_worker_lock
from .torrent_direct_state import direct_candidate_urls, hoster_page, runtime_direct_headers, validate_direct_url, private_context
from .direct_dns_failure import mirrors_failed, unresolved_host
from .torrent_direct_diagnostics import begin_attempt, record_attempt_failure, final_failure
from .torrent_shared import TERMINAL_STATES, enqueue_lock
from .torrent_install_trace import TorrentInstallTraceMixin
from .i18n import tr
PROGRESS_EVERY_S=5.0
class TorrentDirectMixin(TorrentInstallTraceMixin):
    def retry_direct(self,jid):
        from .direct_retry_control import retry_public
        return retry_public(self,jid)
    def _start_direct_worker(self, jid):
        """Start/resume one direct HTTP payload worker without blocking Decky RPC."""
        if self.installer.downloads.shutdown_requested():return False
        with self._direct_lock:
            t=self._direct_threads.get(jid)
            if t and t.is_alive():
                return False
            t=threading.Thread(target=self._direct_worker,args=(jid,),daemon=True,name=f'gamedeck-direct-{jid[:8]}')
            self._direct_threads[jid]=t;t.start();return True
    def _direct_worker(self, jid):
        try:token=self.installer.downloads.runtime_token()
        except Exception:return
        lease=acquire_direct_worker_lock(self.root,jid,lambda:self.installer.downloads.shutdown_requested(token))
        if lease is None:return
        async def run():
            j=self.get(jid,False) or {}
            if j.get('waiting_network'):self._patch(jid,waiting_network=False)   # stopped while it waited: it starts again
            parts=self._direct_runtime_parts.get(jid) or (j.get('direct_parts') if isinstance(j.get('direct_parts'),list) else [])
            save=self._staging_dir(j)
            if not parts or not save:
                raise RuntimeError(tr('Descripteur de téléchargement direct incomplet', 'Incomplete direct download descriptor'))
            self._ensure_dir(save)
            await asyncio.to_thread(cleanup_legacy_direct_subdirs,save)
            downloaded=[];total=max(1,len(parts))
            completed=dict(j.get('direct_completed') or {}) if isinstance(j.get('direct_completed'),dict) else {}
            for idx,part in enumerate(parts):
                if self.installer.downloads.shutdown_requested(token):raise RuntimeError('runtime arrêté')
                if cancelled(self,jid):return  # Cancelled, or held by the user.
                base=idx*100.0/total
                span=100.0/total
                existing=completed_direct_path(save,part,completed)
                if existing is not None:
                    downloaded.append(existing)
                    self._patch(jid,status='downloading',progress=round((idx+1)*100.0/total,1),
                                state=tr(f'volume {idx+1}/{total} · déjà validé', f'volume {idx+1}/{total} · already checked'),last_progress_at=int(time.time()),
                                install_message=tr(f'Reprise directe · volume {idx+1}/{total} déjà validé', f'Direct resume · volume {idx+1}/{total} already checked'))
                    continue
                completed,discarded=await asyncio.to_thread(discard_invalid_completed,save,part,completed)
                if discarded:self._patch(jid,direct_completed=completed)
                def started(did,idx=idx):
                    if started_while_held(self,jid,did) or cancelled(self,jid):return
                    self._patch(jid,status='downloading',state=f'volume {idx+1}/{total}',current_download_id=did,
                                install_message=tr(f'Téléchargement direct · volume {idx+1}/{total}', f'Direct download · volume {idx+1}/{total}'))
                def progress(pct,idx=idx,base=base,span=span,said=[-PROGRESS_EVERY_S]):
                    # The line's own speed and bytes come from the transfer; this one writes the whole list of jobs.
                    if pct<100 and time.monotonic()-said[0]<PROGRESS_EVERY_S:return
                    if cancelled(self,jid):return
                    said[0]=time.monotonic()
                    val=round(min(99.9,base+span*max(0,min(100,float(pct)))/100.0),1)
                    self._patch(jid,status='downloading',progress=val,state=f'volume {idx+1}/{total}',last_progress_at=int(time.time()))
                if not direct_candidate_urls(part) and hoster_page(part):  # Resumed after a restart, or queued during a hoster's delay: its page gives the link.
                    from .torrent_direct_hoster import hoster_part
                    part=await hoster_part(self,jid,part,idx,total,token)
                    if part is None:return
                refreshed=False
                while True:
                    urls=direct_candidate_urls(part)
                    last_error=None;path=None;unresolved=[]  # Per mirror, its host when the DNS did not resolve it
                    request_headers=part.get('_headers') if isinstance(part.get('_headers'),dict) else None
                    for attempt,url in enumerate(urls,1):
                        safe_attempt=begin_attempt(self,jid,url,idx,total,attempt,len(urls))
                        try:
                            if attempt>1:
                                self._patch(jid,state=f'volume {idx+1}/{total} · miroir {attempt}/{len(urls)}',
                                            install_message=f'Repli miroir · volume {idx+1}/{total}')
                                # What is written stays, to be compared with this mirror before anything is added to it.
                                await asyncio.to_thread(keep_or_remove,Path(save)/part['filename'])
                            # The last link is retried in place (sleep/network drop); earlier ones fail over.
                            path=await http_resilient(self,jid,url,part,j,save,started,progress,token,idx,total,delays=RETRY_DELAYS if attempt==len(urls) else (),headers=request_headers,aria_headers=bool(part.get('_aria2c_ready')))
                            break
                        except Exception as ex:
                            last_error=ex;unresolved.append(unresolved_host(ex,url))
                            if not holding(self,jid):record_attempt_failure(self,jid,safe_attempt,idx,total,attempt,len(urls),ex)  # A pause is no failed mirror.
                            if self.installer.downloads.shutdown_requested(token) or cancelled(self,jid):raise  # A cancelled transfer tries no other mirror.
                            if attempt<len(urls):self._patch(jid,state=tr(f'volume {idx+1}/{total} · miroir {attempt} en échec', f'volume {idx+1}/{total} · mirror {attempt} failed'),install_message=tr(f'Miroir {attempt}/{len(urls)} inaccessible · essai du suivant', f'Mirror {attempt}/{len(urls)} unreachable · trying the next one'))
                    if path is not None or refreshed or not hoster_page(part) or self.installer.downloads.shutdown_requested(token):break
                    refreshed=True  # A hoster's link does not live for ever: its page is asked once for a new one.
                    from .torrent_direct_hoster import hoster_part
                    part=await hoster_part(self,jid,part,idx,total,token)
                    if part is None:return
                if path is None:
                    raise mirrors_failed(idx,total,last_error,unresolved)
                path=Path(path);downloaded.append(path)
                try:size=int((await asyncio.to_thread(path.stat)).st_size)
                except OSError:size=0
                if size>0:
                    completed[part['filename']]={'size':size,'completed_at':int(time.time())}
                self._patch(jid,progress=round((idx+1)*100.0/total,1),last_progress_at=int(time.time()),direct_completed=completed)
            if cancelled(self,jid):return
            if not downloaded:raise RuntimeError(tr('Aucun volume téléchargé', 'No volume downloaded'))
            first=downloaded[0]
            self._patch(jid,status='ready',progress=100,content_path=str(first),name=first.name,
                        part_files=[x.name for x in downloaded],current_download_id='',state='ready',direct_parts=[],direct_completed={})
            self._trace_install(jid, 'download-staging-ready', 'Volumes directs prêts pour analyse/extraction', staging_dir=save, first_file=first, files=[x.name for x in downloaded], volumes=len(downloaded))
        try:
            asyncio.run(run())
            latest=self.get(jid,False) or {}
            if latest.get('status')=='ready':
                self._log('info',f'direct payload ready {jid}: {latest.get("title")} ({len(latest.get("part_files") or [])} volume(s))')
        except Exception as ex:
            latest=self.get(jid,False) or {}
            if self.installer.downloads.shutdown_requested(token):
                if latest.get('status')!='error':
                    if latest.get('direct_resume_requires_source'):self._patch(jid,status='error',state='error',current_download_id='',error='Lien direct temporaire non persisté — relancer le téléchargement depuis la fiche du jeu.')
                    else:self._patch(jid,status='queued',state='interrupted',current_download_id='',error='')
            elif not cancelled(self,jid):final_failure(self,jid,latest,ex)
        finally:
            lease.release();settle(self,jid)
            with self._direct_lock:self._direct_threads.pop(jid,None)
    def enqueue_direct(self, item):
        """Queue HTTP archive volume(s), then reuse the analysed install pipeline.
        Network transfer runs in a worker so multi-GB downloads never hold Decky RPC.
        """
        item=dict(item or {})
        normalized,refused=normalize_direct_parts(item)
        if refused:return refused
        with enqueue_lock(self):
            from .direct_payload_reuse import reused;again=reused(self,item)  # Complete volumes are installed, not fetched again
            if again:return {'ok':True,'queued':True,'already':True,'reused_payload':True,'torrent_job':again,'job_id':again['id'],'direct':True}
            active=next((x for x in self.store.load() if x.get('type')=='direct' and x.get('catalog_id')==item.get('catalog_id')
                         and x.get('source_id')==item.get('id') and x.get('status') not in TERMINAL_STATES | {'error'}),None)
            if active:
                if active.get('status') in {'queued','downloading'}:self._start_direct_worker(active['id'])
                elif active.get('status')=='paused':self.resume(active['id']);active=self.get(active['id'],False) or active  # Asked for again, a held download goes on
                return {'ok':True,'queued':True,'already':True,'torrent_job':active,'job_id':active['id'],'direct':True}
            return self._reserve_direct_job(item,normalized)
    def _reserve_direct_job(self,item,normalized):
        from .direct_resolution_state import reserve_direct_job
        return reserve_direct_job(self,item,normalized)


def normalize_direct_parts(item):
    """(the parts of ``item`` checked and normalised, None) or (None, the refusal): HTTPS only, safe and distinct names,
    1 to 256 volumes. Shared by enqueue_direct and a debrid service's hand-over (debrid_lane)."""
    parts=item.get('parts') if isinstance(item.get('parts'),list) else []
    if not parts:
        parts=[{'url':item.get('url'),'mirrors':item.get('mirrors') or [],'filename':item.get('filename') or 'download.bin','checksum':item.get('checksum'),'_headers':item.get('_headers') or {},'_aria2c_ready':item.get('_aria2c_ready')}]
    if not 1 <= len(parts) <= 256:
        return None,{'ok':False,'error':tr('Nombre de volumes directs invalide', 'Invalid number of direct volumes')}
    from .safety import safe_filename;from .download_checksum import verifiable_checksum
    normalized=[];seen=set()
    from .account_links import needs_account
    for index,raw in enumerate(parts,1):
        if not isinstance(raw,dict):return None,{'ok':False,'error':tr('Volume direct invalide', 'Invalid direct volume')}
        links=[u for u in [raw.get('url'),*(raw.get('mirrors') or [])] if isinstance(u,str) and u.strip()]
        if any(needs_account(u) for u in links):   # Only the source's signed-in visitors get these (account_links)
            links=[u for u in links if not needs_account(u)]
            if not links:return None,{'ok':False,'account_only':True,'error':tr('Ce fichier n’est téléchargeable qu’avec un compte sur le site de la source : choisir une autre méthode.', 'This file can only be downloaded with an account on the source’s site: choose another method.')}
            raw={**raw,'url':links[0],'mirrors':links[1:]}
        url=validate_direct_url(raw.get('url'))
        if not url:return None,{'ok':False,'error':tr('URL HTTPS directe invalide', 'Invalid direct HTTPS URL')}
        filename=str(raw.get('filename') or Path(urllib.parse.urlsplit(url).path).name or f'part-{index:03d}.bin')
        try:filename=safe_filename(filename)
        except Exception as ex:return None,{'ok':False,'error':tr(f'Nom de volume invalide : {ex}', f'Invalid volume name: {ex}')}
        if filename.casefold() in seen:return None,{'ok':False,'error':tr(f'Volumes directs dupliqués : {filename}', f'Duplicated direct volumes: {filename}')}
        seen.add(filename.casefold())
        mirrors=[]
        for candidate in raw.get('mirrors') or []:
            candidate=validate_direct_url(candidate)
            if not candidate:return None,{'ok':False,'error':tr('Miroir HTTPS direct invalide', 'Invalid direct HTTPS mirror')}
            if candidate!=url and candidate not in mirrors:mirrors.append(candidate)
        row={'url':url,'mirrors':mirrors,'filename':filename,'checksum':verifiable_checksum(raw.get('checksum')) or None}  # btih/crc never abort a download
        headers=runtime_direct_headers(item,raw)
        if headers:row['_headers']=headers;row.update({'_aria2c_ready':True} if raw.get('_aria2c_ready') is True else {})
        normalized.append(private_context(item,raw,row,index-1,len(parts)))
    return normalized,None

__all__=['TorrentDirectMixin','normalize_direct_parts']
