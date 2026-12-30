"""Bounded aria2 subprocess runner for direct HTTP downloads."""
from __future__ import annotations

import asyncio
from collections import deque
import subprocess
import threading
import time
from pathlib import Path

from .download_common import DownloadCancelled, DownloadInterrupted, _PCT, background_command, terminate_async_process
from .download_hold import DownloadPaused, paused, before_engine, held
from .download_diagnostics import aria_failure_diagnostic, diagnostic_log_line, safe_download_url, sanitize_download_text
from .download_http_metrics import aria_metrics
from .user_context import safe_write_text
from .i18n import tr
from .play_rate_limit import RATE

ALMOST=98   # Per cent: a file about to end keeps its speed
_REDIRECT_CAPS={}
_REDIRECT_CAPS_LOCK=threading.Lock()

def cancel_marks(owner):
    """The transfers whose cancel has begun: set before aria2 is stopped, so its exit is never read as a failure."""
    return owner.__dict__.setdefault('_cancel_marks', set())


def cancel_begun(owner, did):
    return did in getattr(owner, '_cancel_marks', ())


def aria2_supports_no_redirect(aria):
    key=str(aria or '')
    with _REDIRECT_CAPS_LOCK:
        if key in _REDIRECT_CAPS:return _REDIRECT_CAPS[key]
    ok=False
    try:
        r=subprocess.run([key,'--help=#http'],capture_output=True,text=True,timeout=3,check=False)
        ok='--max-redirect' in ((r.stdout or '')+'\n'+(r.stderr or ''))
    except (OSError,subprocess.SubprocessError,ValueError):pass
    with _REDIRECT_CAPS_LOCK:_REDIRECT_CAPS[key]=ok
    return ok


async def run_aria_download(owner, *, did, aria, aria_url, safe_url, job_dir, filename, aria_input, tls_args, on_progress, runtime_token, headers=None, no_redirect=False):
    lines=[aria_url]
    # aria2 ignores the command-line --out for URIs read from --input-file (documented):
    # the file was saved under the URL / Content-Disposition name, so GameDeck then looked for
    # a file that did not exist. The name must be given per entry, in the input file.
    name=str(filename or '')
    if name and '\r' not in name and '\n' not in name:lines.append(f'  out={name}')
    for key,value in dict(headers or {}).items():
        name=str(key or '').strip();val=str(value or '').strip()
        if name and val and '\r' not in name+val and '\n' not in name+val:lines.append(f'  header={name}: {val}')
    secret_input='\n'.join(lines)+'\n'
    if owner.user:
        await asyncio.to_thread(owner.user.write_text, aria_input, secret_input, 0o600)
    else:
        await asyncio.to_thread(safe_write_text, aria_input, secret_input, 0o600)
    log=getattr(owner,'_log',None)
    from .download_room import running_low
    async def once(again):
        """One run of aria2. Returns its exit code, its last lines, why it was stopped, and whether the limit changed."""
        rate=RATE.rate
        cmd=background_command([
            aria, '--no-conf=true', '--continue=true', '--allow-overwrite=true', '--auto-file-renaming=false',
            *(['--max-redirect=0'] if no_redirect else []), '--check-certificate=true', '--summary-interval=1',
            '--dir', str(job_dir), '--out', filename, '--input-file', str(aria_input), *tls_args,
            # The limit chosen for while a game runs. aria2 runs without RPC: it is started again when the limit changes.
            *RATE.aria2_args(),
        ])
        if owner.user:cmd=owner.user.command(cmd)
        start=await asyncio.to_thread(before_engine,Path(job_dir)/filename,'aria2')  # Only a file aria2 can continue is left to it
        if callable(log):log('info',diagnostic_log_line(f'direct aria2 {did} '+('relancé' if again else 'démarré'),{
            'transport_engine':'aria2','attempt_url':safe_url,'resolved_url':safe_download_url(aria_url),
            'failure_detail':f'binaire={Path(str(aria)).name}'+(f' · suite du fichier ({start})' if start else '')+(f' · limite {rate//1048576} Mo/s' if rate else ' · sans limite' if again else ''),
        }))
        proc=None;tail=deque(maxlen=24);last=-1;low='';changed=False
        try:
            proc=await asyncio.create_subprocess_exec(*cmd,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.STDOUT)
            with owner._process_lock:owner.processes[did]=proc
            if held(owner,did):proc.terminate()  # Held between its start and here.
            await owner._apatch(did,diagnostic_stage='aria2-transfer')
            while True:
                line=await proc.stdout.readline()
                if not line:break
                clean=sanitize_download_text(line.decode('utf-8','replace'),900)
                if clean:tail.append(clean)
                metrics=aria_metrics(line);match=_PCT.search(line)
                if match and int(match.group(1))!=last:
                    last=int(match.group(1));metrics['progress']=last
                    low=low or running_low(job_dir/filename)   # Stopped before the disk is full
                    if low:proc.terminate()
                    metrics.setdefault('progress_indeterminate',False)
                    if on_progress:
                        try:await asyncio.to_thread(on_progress,last)
                        except Exception:pass
                if metrics:
                    metrics['last_progress_at']=int(time.time());await owner._apatch(did,**metrics)
                if not changed and not low and RATE.rate!=rate and 0<=last<ALMOST:
                    changed=True
                    proc.terminate()   # Not killed: it writes its control file before it goes
            return await proc.wait(),tail,low,changed
        except asyncio.CancelledError:
            await terminate_async_process(proc);raise
        finally:
            with owner._process_lock:owner.processes.pop(did,None)
    def leaving():
        return owner.shutdown_requested(runtime_token) or held(owner,did) or cancel_begun(owner,did) or (owner.get(did) or {}).get('status')=='cancelled'
    try:
        rc,tail,low,changed=await once(False)
        while rc and changed and not low and not await asyncio.to_thread(leaving):
            rc,tail,low,changed=await once(True)
    finally:
        try:await asyncio.to_thread(aria_input.unlink,missing_ok=True)
        except OSError:pass
    if owner.shutdown_requested(runtime_token):raise DownloadInterrupted(tr('Téléchargement interrompu par le rechargement du Catalogue', 'Download interrupted by the reload of the Catalog'))
    if cancel_begun(owner,did) or (await owner._aget(did) or {}).get('status')=='cancelled':raise DownloadCancelled(tr('Téléchargement annulé', 'Download cancelled'))
    if held(owner,did):raise DownloadPaused(paused())
    if low:raise RuntimeError(low)
    diag={}
    if rc:
        diag=aria_failure_diagnostic(rc,aria_url,'\n'.join(tail));await owner._apatch(did,**diag)
        if callable(log):log('warning' if rc in {22,28} else 'error',diagnostic_log_line(f'direct aria2 {did} échec',diag))
    return rc,diag


__all__=['aria2_supports_no_redirect','cancel_begun','cancel_marks','run_aria_download']
