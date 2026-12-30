"""HTTPS/aria2 transport behavior for :class:`DownloadManager`."""
import asyncio
import shutil
import time
import urllib.parse
import uuid
from pathlib import Path

from .download_aria_fallback import retry_http_with_urllib
from .download_aria_runner import aria2_supports_no_redirect, run_aria_download
from .download_common import DownloadCancelled, DownloadInterrupted, file_digest, parse_checksum, terminate_async_process
from .download_hold import DownloadPaused, continuable, handover_path, hold, leftovers, note_path, release
from .download_other_mirror import settle as settle_mirror
from .download_diagnostics import diagnostic_log_line, exception_diagnostic, safe_download_url, sanitize_download_text
from .download_http_metrics import urllib_fetch
from .network_redirect import resolve_https_redirects
from .safety import safe_filename
from .tls_trust import aria2_tls_args, describe_tls_error
from .i18n import tr




def _obvious_error_landing(url):
    try:
        p=urllib.parse.urlsplit(str(url or ''));host=(p.hostname or '').casefold().removeprefix('www.');path=(p.path or '/').rstrip('/').casefold() or '/'
    except (TypeError,ValueError):return False
    # Known file-host error endpoint observed in SteamRip/GameSourceHub manifests.
    # This is detection only: GameDeck does not bypass challenge/landing pages.
    return host=='megadb.net' and path in {'/error','/404','/not-found','/notfound'}


def _looks_like_html_file(path):
    try:
        with open(path,'rb') as fh:head=fh.read(4096).lstrip().lower()
    except OSError:return False
    return head.startswith((b'<!doctype html',b'<html',b'<head',b'<body')) or b'<html' in head[:1024]

def _public_source(url):
    """Persist only the origin, never signed query/path credentials."""
    try:
        p=urllib.parse.urlsplit(str(url or ''));host=p.hostname or '';port=f':{p.port}' if p.port else ''
        return f'{p.scheme}://{host}{port}' if p.scheme and host else ''
    except (ValueError,TypeError):return ''


class DownloadTransportMixin:
    def _urllib_fetch(self,url,target,did,on_progress=None,runtime_token=None,headers=None):
        return urllib_fetch(self,url,target,did,on_progress,runtime_token,headers)

    async def http(self,url,filename,checksum=None,title=None,directory=None,on_started=None,on_progress=None,headers=None,allow_aria_headers=False):
        url=str(url)
        if not url.startswith('https://'):raise ValueError(tr('HTTPS requis pour les téléchargements directs', 'HTTPS required for direct downloads'))
        if any(ord(ch)<=0x20 or ord(ch)==0x7f for ch in url):raise ValueError(tr('URL de téléchargement invalide (espace ou caractère de contrôle)', 'Invalid download URL (space or control character)'))
        runtime_token=self.runtime_token();expected=parse_checksum(checksum);filename=safe_filename(filename)
        target_dir=Path(directory) if directory is not None else self.directory
        if self.user:await asyncio.to_thread(self.user.ensure_dir,target_dir)
        else:await asyncio.to_thread(target_dir.mkdir,parents=True,exist_ok=True)
        did=str(uuid.uuid4());isolated=directory is None;job_dir=target_dir/f'.gamedeck-{did}' if isolated else target_dir
        if isolated:
            if self.user:await asyncio.to_thread(self.user.ensure_dir,job_dir,0o700)
            else:await asyncio.to_thread(job_dir.mkdir,parents=False,exist_ok=False,mode=0o700)
        target=job_dir/filename;safe_url=safe_download_url(url)
        await self._aappend({'id':did,'title':title or filename,'source':_public_source(url),'target':str(target),'status':'queued','progress':0,
                             'type':'http','progress_indeterminate':True,'created_at':int(time.time()),'attempt_url':safe_url,'diagnostic_stage':'queued'})
        if on_started:
            try:await asyncio.to_thread(on_started,did)
            except Exception:pass
        safe_headers={str(k):str(v) for k,v in dict(headers or {}).items() if str(k).casefold() in {'user-agent','cookie','referer','authorization'} and v and '\r' not in str(k)+str(v) and '\n' not in str(k)+str(v)}
        aria=(self.aria2_resolver() if self.aria2_resolver else shutil.which('aria2c')) if (not safe_headers or allow_aria_headers) else None
        aria_no_redirect=False;aria_skip_reason=''
        if aria:
            aria_no_redirect=await asyncio.to_thread(aria2_supports_no_redirect,aria)
            if safe_headers and allow_aria_headers and not aria_no_redirect:
                aria_skip_reason='headers authentifiés · aria2 sans blocage fiable des redirections';aria=None
        aria_input=job_dir/('.aria2-input' if isolated else f'.gamedeck-{did}.aria2-input')
        try:
            await self._apatch(did,status='downloading');aria_url=''
            compared=await asyncio.to_thread(settle_mirror,url,safe_headers,target)   # The start came from another mirror
            if compared:self._log('info',diagnostic_log_line(f'direct {did} autre miroir',{'attempt_url':safe_url,'failure_detail':'même fichier, la suite est demandée' if compared=='same' else 'autre fichier ou pas de reprise, départ de zéro'}))
            if aria:
                await self._apatch(did,transport_engine='aria2',diagnostic_stage='redirect-resolve')
                try:
                    aria_url=url if (safe_headers and allow_aria_headers) else await asyncio.to_thread(resolve_https_redirects,url,timeout=15)
                    await self._apatch(did,resolved_url=safe_download_url(aria_url))
                    if _obvious_error_landing(aria_url):
                        raise RuntimeError(tr('Le miroir direct renvoie vers une page d’erreur MegaDB — choisir un autre miroir ou une autre version', 'The direct mirror leads to a MegaDB error page — choose another mirror or another version'))
                except Exception as exc:
                    details=exception_diagnostic(exc,url,stage='redirect-resolve');await self._apatch(did,**details)
                    self._log('error',diagnostic_log_line(f'direct redirect {did} échec',{'transport_engine':'aria2',**details}));raise
            tls_args=aria2_tls_args(url,aria_url) if aria else None
            if aria and tls_args is not None:
                rc,aria_diag=await run_aria_download(self,did=did,aria=aria,aria_url=aria_url,safe_url=safe_url,job_dir=job_dir,
                    filename=filename,aria_input=aria_input,tls_args=tls_args,on_progress=on_progress,runtime_token=runtime_token,headers=safe_headers if allow_aria_headers else None,no_redirect=aria_no_redirect)
                if rc in {22,28}:
                    await self._apatch(did,transport_fallback_reason=('aria2-http-header' if rc==22 else 'aria2-option-incompatible'),diagnostic_stage='fallback-http')
                    self._log('warning',diagnostic_log_line(f'direct {did} repli HTTP GameDeck',{**aria_diag,'failure_detail':f"{aria_diag.get('aria_exit_reason')} → tentative moteur HTTP intégré"}))
                    await retry_http_with_urllib(self,url,target,did,on_progress,runtime_token,safe_headers)
                elif rc:raise RuntimeError(f"aria2c exited {rc} — {aria_diag.get('aria_exit_reason') or f'code {rc}'}")
            else:
                reason=aria_skip_reason or ('headers authentifiés' if safe_headers else ('chaîne TLS nécessitant le moteur intégré' if aria else 'aria2 indisponible'))
                await self._apatch(did,transport_engine='urllib',diagnostic_stage='http-open')
                self._log('info',diagnostic_log_line(f'direct http {did} démarré',{'transport_engine':'urllib','attempt_url':safe_url,'failure_detail':reason}))
                args=(url,target,did,on_progress,runtime_token,safe_headers) if safe_headers else (url,target,did,on_progress,runtime_token)
                await asyncio.to_thread(self._urllib_fetch,*args)
            # An engine that exits 0 without the expected file is a failure, never « complete ».
            if not await asyncio.to_thread(target.is_file):
                engine=(await self._aget(did) or {}).get('transport_engine') or ('aria2' if aria else 'urllib')
                await self._apatch(did,failure_kind='missing-file',failure_stage=f'{engine}-payload',failure_detail=tr('Fichier attendu absent après le téléchargement', 'Expected file missing after the download'),diagnostic_stage=f'{engine}-payload')
                raise RuntimeError(tr('Téléchargement terminé sans le fichier attendu', 'Download finished without the expected file'))
            # Both engines can encounter hoster error pages mislabeled as generic binary.
            # Validate the first bytes before checksums/extraction so HTML never reaches the
            # archive analyzer even when Content-Type is missing or application/octet-stream.
            if await asyncio.to_thread(_looks_like_html_file,target):
                try:await asyncio.to_thread(target.unlink,missing_ok=True)
                except OSError:pass
                engine=(await self._aget(did) or {}).get('transport_engine') or ('aria2' if aria else 'urllib')
                await self._apatch(did,failure_kind='unexpected-content',failure_stage=f'{engine}-payload',failure_detail=tr('Réponse HTML reçue à la place du fichier', 'HTML answer received instead of the file'),diagnostic_stage=f'{engine}-payload')
                raise RuntimeError(tr('Le lien direct renvoie une page web au lieu du fichier — choisir un autre miroir ou une version Torrent', 'The direct link returns a web page instead of the file — choose another mirror or a Torrent version'))
            if expected:
                await self._apatch(did,status='verifying');got=await asyncio.to_thread(file_digest,target,expected[0])
                if got!=expected[1]:
                    try:await asyncio.to_thread(target.unlink)
                    except OSError:pass
                    raise RuntimeError(tr(f'Checksum {expected[0]} invalide : fichier supprimé', f'Invalid {expected[0]} checksum: file deleted'))
                if (await self._aget(did) or {}).get('status')=='cancelled':raise DownloadCancelled(tr('Téléchargement annulé', 'Download cancelled'))
            if self.user:await asyncio.to_thread(self.user.own,target)
            await asyncio.to_thread(note_path(target).unlink,missing_ok=True);await asyncio.to_thread(handover_path(target).unlink,missing_ok=True)   #
            size=(await asyncio.to_thread(target.stat)).st_size
            await self._apatch(did,status='complete',progress=100,progress_indeterminate=False,downloaded=size,size=size,dlspeed=0,eta=0,diagnostic_stage='complete')
            if on_progress:
                try:await asyncio.to_thread(on_progress,100)
                except Exception:pass
            return target
        except DownloadInterrupted as exc:
            # Held by the user — the same path as a reload: the file stays where the transfer has its own folder.
            await self._apatch(did,status='cancelled' if isinstance(exc,DownloadPaused) else 'error',interrupted=True,error=str(exc),dlspeed=0,eta=0);release(self,did)
            try:await asyncio.to_thread(aria_input.unlink,missing_ok=True)
            except OSError:pass
            if isolated:await self._cleanup_http_job(target,aria_input,job_dir,True)
            raise
        except (asyncio.CancelledError,DownloadCancelled):
            with self._process_lock:self.processes.pop(did,None)
            await self._apatch(did,status='cancelled')
            await self._cleanup_http_job(target,aria_input,job_dir,isolated);raise
        except Exception as exc:
            friendly=describe_tls_error(exc,url);current=await self._aget(did) or {}
            details=exception_diagnostic(exc,url,stage=current.get('diagnostic_stage') or 'download')
            for key in ('failure_kind','failure_stage','failure_detail','attempt_url','resolved_url','http_status','os_errno'):
                if current.get(key) not in (None,''):details[key]=current.get(key)
            await self._apatch(did,status='error',error=friendly or sanitize_download_text(exc,1000),**details)
            self._log('error',diagnostic_log_line(f'direct {did} échec final',{'transport_engine':current.get('transport_engine') or details.get('transport_engine'),**details}))
            await self._cleanup_http_job(target,aria_input,job_dir,isolated,keep=(not isolated) and await asyncio.to_thread(continuable,target))  # A file an engine can take up stays; never in a one-off folder, which no later try finds again
            if friendly:raise RuntimeError(friendly) from exc
            raise

    async def _cleanup_http_job(self,target,aria_input,job_dir,remove_job_dir=True,keep=False):
        for leftover in ((handover_path(target),aria_input) if keep else (*leftovers(target),aria_input)):
            try:await asyncio.to_thread(leftover.unlink,missing_ok=True)
            except OSError:pass
        if remove_job_dir:
            try:await asyncio.to_thread(job_dir.rmdir)
            except OSError:pass

    def release_artifact(self,path):
        p=Path(path);parent=p.parent;prefix='.gamedeck-'
        if not parent.name.startswith(prefix):return False
        try:uuid.UUID(parent.name[len(prefix):])
        except (ValueError,AttributeError):return False
        try:parent.rmdir();return True
        except OSError:return False

    def hold(self,did):
        """Stop one transfer and keep what it wrote, to go on from there later: see download_hold."""
        return hold(self,did)

    async def cancel(self,did):
        from .download_aria_runner import cancel_marks
        with self._process_lock:proc=self.processes.get(did)
        marks=cancel_marks(self);marks.add(did)   # Before aria2 dies: its exit code is a cancel, not « aria2c exited 7 »
        try:
            stopped,error=await terminate_async_process(proc)
            if not stopped:return {'ok':False,'error':error or tr('Téléchargement impossible à arrêter', 'The download cannot be stopped')}
            await self._apatch(did,status='cancelled');return {'ok':True}
        finally:marks.discard(did)
