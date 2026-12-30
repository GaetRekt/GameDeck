"""Same-link retries for direct downloads ."""
from pathlib import Path
from .i18n import tr
# Suspend/resume and short network drops. The connection dies while the console sleeps;
# retrying the SAME link retries the transfer before moving to another mirror.
# A partial file an engine can take up again is kept (download_hold.continuable) and the next attempt goes on from it.
# Each retry is also recorded with the redacted URL and classified
# transport failure so a diagnostic can explain *why* the retry happened.
# The attempts end once they have cost as many bytes as the file itself (52 GB archive on a console: 17.9 GB, then
# 8.6 GB, then a third start). Only the bytes an attempt brought count: what it went on from was counted before.
# When nothing answers on the network, no link is at fault: the download waits for it (network_wait).
RETRY_DELAYS=(5,15,45)
CUT_DELAYS=(5,)   # A link that is not the last and had given bytes: once more before the next mirror


def cancelled(pipe, jid):
    """True from the moment the user's cancel begins — before the download process is stopped, so that its death is
    never taken for a lost connection. Measured on a console: a download cancelled at 14 % was retried
    five seconds later (« Connexion perdue · nouvelle tentative 1/3 »), finished and installed the game.
    A transfer the user holds is stopped the same way — nothing of it is retried (torrent_direct_hold)."""
    return jid in getattr(pipe,'_cancelling',()) or jid in getattr(pipe,'_holding',()) or (pipe.get(jid,False) or {}).get('status') in ('cancelled','paused')


def _number(value):
    try:return max(0,int(value or 0))
    except (TypeError,ValueError,OverflowError):return 0


def _brought(child,held):
    """The bytes this attempt received: what it went on from is part of ``downloaded``, for both engines."""
    came=_number(child.get('downloaded'))
    before=_number(child.get('continued_from')) if child.get('transport_engine')=='urllib' else held
    return came-before if came>=before else came


def _left_alone(pipe,jid,downloads,token,every=10):
    """Asked every second while a download waits: the marks in memory each time, the list of jobs on disk now and then."""
    asked=[0]
    def stopped():
        asked[0]+=1
        return (downloads.shutdown_requested(token) or jid in getattr(pipe,'_cancelling',()) or jid in getattr(pipe,'_holding',())
                or (asked[0]%every==1 and cancelled(pipe,jid)))
    return stopped


async def http_resilient(pipe, jid, url, part, job, save, started, progress, token, idx, total, delays=RETRY_DELAYS, headers=None, aria_headers=False):
    import asyncio
    import time
    from urllib.error import HTTPError
    from .download_diagnostics import diagnostic_log_line, safe_download_url, sanitize_download_text
    from .torrent_direct_diagnostics import emit_log
    from .direct_expiry import refresh_part
    from . import network_wait
    from .download_other_mirror import kept_bytes
    downloads=pipe.installer.downloads
    safe_url=safe_download_url(url);lost=0;attempt=0;offline_since=None;target=Path(save)/part['filename']
    while True:
        held=await asyncio.to_thread(kept_bytes,target)
        previous_child=str((pipe.get(jid,False) or {}).get('current_download_id') or '')
        try:
            if await refresh_part(part):url=part['url'];headers=part.get('_headers');aria_headers=bool(part.get('_aria2c_ready'))
            return await downloads.http(url,part['filename'],part.get('checksum'),job.get('title') or part['filename'],directory=save,
                                        on_started=started,on_progress=progress,headers=headers,allow_aria_headers=aria_headers)
        except Exception as ex:
            if cancelled(pipe,jid):raise
            kept=await asyncio.to_thread(kept_bytes,target)
            current=pipe.get(jid,False) or {}
            child_id=str(current.get('current_download_id') or '')
            child=downloads.get(child_id) if child_id and child_id!=previous_child else {}
            text=str(ex).lower()
            terminal=('checksum','annul','cancel','page web au lieu du fichier','web page instead of the file','non téléchargeable','cannot be downloaded automatically','certificate_verify_failed','certificate verify failed','unable to get local issuer certificate',
                      # A full disk is not a lost connection: no retry, no other mirror (download_room, aria2's exit 9, ENOSPC).
                      'espace insuffisant','espace disque insuffisant','no space','not enough disk space')
            details={
                'transport_engine':child.get('transport_engine'),
                'attempt_url':child.get('attempt_url') or safe_url,
                'resolved_url':child.get('resolved_url'),
                'http_status':child.get('http_status'),
                'aria_exit_code':child.get('aria_exit_code'),
                'aria_exit_reason':child.get('aria_exit_reason'),
                'failure_kind':child.get('failure_kind'),
                'failure_stage':child.get('failure_stage'),
                'failure_detail':child.get('failure_detail') or sanitize_download_text(ex,900),
            }
            raw_status=ex.code if isinstance(ex,HTTPError) else details.get('http_status')
            try:http_status=int(raw_status) if isinstance(raw_status,(int,str)) and not isinstance(raw_status,bool) else 0
            except ValueError:http_status=0
            expiry=part.get('_expires_at') or 0
            renewing_auth=(bool(child) and http_status in (401,403) and callable(part.get('_gsh_refresh'))
                           and isinstance(expiry,(int,float)) and not isinstance(expiry,bool) and 0<expiry<=time.time()+5)
            # A signed GameSourceHub link refused (403) once
            # hundreds of megabytes had come through had expired without announcing its end; it is resolved again, once.
            came=_number(child.get('downloaded'));brought=_brought(child,held)
            if (not renewing_auth and http_status in (401,403) and came>0 and callable(part.get('_gsh_refresh'))
                    and not part.get('_renewed_after_refusal')):
                part.update(_renewed_after_refusal=True,_expires_at=1);renewing_auth=True
            permanent_http=400<=http_status<500 and http_status not in (408,425,429) and not renewing_auth
            if http_status:details.update(http_status=http_status,failure_kind='http')
            if brought:offline_since=None
            lost+=brought;spent=0<_number(child.get('size'))<=lost
            final=(spent or permanent_http or getattr(ex,'authoritative',False) or getattr(ex,'retryable',None) is False
                   or downloads.shutdown_requested(token) or any(marker in text for marker in terminal))
            if not final and http_status<400 and not await asyncio.to_thread(network_wait.reachable):
                if offline_since is None:offline_since=time.monotonic()
                words=network_wait.waiting_words(kept)
                pipe._patch(jid,state=words,install_message=words,waiting_network=True,dlspeed=0,eta=0,http_status=None,
                            failure_kind=details.get('failure_kind') or 'network',failure_detail=details.get('failure_detail') or sanitize_download_text(ex,900))
                emit_log(pipe,'warning',diagnostic_log_line(f'direct payload {jid} attend le réseau · {kept} octets gardés',details))
                back=await network_wait.wait_for_network(_left_alone(pipe,jid,downloads,token),offline_since)
                pipe._patch(jid,waiting_network=False,install_message='')
                if not back:raise
                emit_log(pipe,'info',f'direct payload {jid} : réseau revenu, le téléchargement continue')
                continue
            if not delays and brought and http_status<400:delays=CUT_DELAYS
            if spent:details['failure_detail']=tr(f'{lost} octets reçus sans finir le fichier : même lien abandonné', f'{lost} bytes received without finishing the file: same link given up')
            if final or attempt>=len(delays):
                emit_log(pipe,'error',diagnostic_log_line(f'direct payload {jid} volume {idx+1}/{total} abandon après tentative {attempt+1}',details))
                raise
            wait=delays[attempt]
            reason=tr(f'Erreur HTTP {http_status}', f'HTTP error {http_status}') if http_status else tr('Connexion perdue', 'Connection lost')
            size=network_wait.size_text(kept)
            pipe._patch(jid,state=tr(f'volume {idx+1}/{total} · reprise dans {wait} s', f'volume {idx+1}/{total} · resuming in {wait} s') if kept else tr(f'volume {idx+1}/{total} · nouveau départ dans {wait} s', f'volume {idx+1}/{total} · new start in {wait} s'),
                        install_message=tr(f'{reason} · le fichier reprend à {size} ({attempt+1}/{len(delays)})', f'{reason} · the file goes on from {size} ({attempt+1}/{len(delays)})') if kept else tr(f'{reason} · le fichier recommence du début ({attempt+1}/{len(delays)})', f'{reason} · the file starts again from the beginning ({attempt+1}/{len(delays)})'),
                        http_status=http_status or None,
                        failure_kind=details.get('failure_kind') or 'network',
                        failure_detail=details.get('failure_detail') or sanitize_download_text(ex,900))
            emit_log(pipe,'warning',diagnostic_log_line(f'direct payload {jid} nouvelle tentative dans {wait}s',details))
            attempt+=1
            # A second at a time: a pause or a cancel during « reprise dans 45 s » is heard at once, so « Reprendre »
            # does not find the worker still asleep and refuse.
            left=_left_alone(pipe,jid,downloads,token)
            for _ in range(int(wait)):
                if left():break
                await asyncio.sleep(1)
            if cancelled(pipe,jid):raise  # Cancelled while it waited: never retried.
