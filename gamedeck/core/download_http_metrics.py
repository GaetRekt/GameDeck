"""HTTP/direct-download telemetry helpers kept out of the transport router."""
import re
import time
import urllib.request

from . import download_hold as hold, download_http_resume as resume
from .download_common import DownloadCancelled, DownloadInterrupted
from .network_redirect import https_opener_factory
from .tls_trust import open_verified
from .download_diagnostics import diagnostic_log_line, exception_diagnostic, safe_download_url
from .i18n import tr
from .play_rate_limit import RATE

_ARIA_RATIO = re.compile(rb"([0-9]+(?:\.[0-9]+)?)([KMGTPE]?i?B)/([0-9]+(?:\.[0-9]+)?)([KMGTPE]?i?B)\((\d+)%\)", re.I)
_ARIA_SPEED = re.compile(rb"(?:DL|SPD):\s*([0-9]+(?:\.[0-9]+)?)([KMGTPE]?i?B)(?:/s|s)?", re.I)
_ARIA_ETA = re.compile(rb"ETA:([^\s\]]+)", re.I)


def _bytes_value(number, unit):
    try: value=float(number)
    except (TypeError,ValueError): return 0
    u=(unit.decode('ascii','ignore') if isinstance(unit,(bytes,bytearray)) else str(unit or '')).upper()
    power={'B':0,'KB':1,'KIB':1,'MB':2,'MIB':2,'GB':3,'GIB':3,'TB':4,'TIB':4,'PB':5,'PIB':5,'EB':6,'EIB':6}.get(u,0)
    return int(value*(1024**power))


def _eta_seconds(raw):
    text=(raw.decode('ascii','ignore') if isinstance(raw,(bytes,bytearray)) else str(raw or '')).strip().lower()
    total=0
    for value,unit in re.findall(r'(\d+)([dhms])',text):total+=int(value)*{'d':86400,'h':3600,'m':60,'s':1}[unit]
    return total


def aria_metrics(line):
    out={};line=line or b''
    ratio=_ARIA_RATIO.search(line)
    if ratio:
        out.update(downloaded=_bytes_value(ratio.group(1),ratio.group(2)),size=_bytes_value(ratio.group(3),ratio.group(4)),progress=int(ratio.group(5)))
        out['progress_indeterminate']=not bool(out['size'])
    speed=_ARIA_SPEED.search(line)
    if speed:out['dlspeed']=_bytes_value(speed.group(1),speed.group(2))
    eta=_ARIA_ETA.search(line)
    if eta:out['eta']=_eta_seconds(eta.group(1))
    return out


CANCEL_CHECK_S = 0.5


def urllib_fetch(owner, url, target, did, on_progress=None, runtime_token=None, headers=None):
    request_headers={'User-Agent':'GameDeck/2.2'}
    for key,value in dict(headers or {}).items():
        name=str(key or '').strip();val=str(value or '').strip()
        if name.casefold() in {'user-agent','cookie','referer','authorization'} and val and '\r' not in val and '\n' not in val:
            request_headers[name]=val
    safe_url=safe_download_url(url)
    owner._patch(did,transport_engine='urllib',attempt_url=safe_url,diagnostic_stage='http-open')
    try:
        req=urllib.request.Request(url,headers=request_headers);last=-1
        build,last_url=https_opener_factory(url)
        opener=lambda again:open_verified(build,again,timeout=30,failed_url=last_url)
        # A file held by the user or cut by a reload goes on from what is written, when the server gives the rest.
        kept=hold.known(target) if hold.before_engine(target,'urllib') else None;why=[]
        first=resume.rest(opener,url,request_headers,*kept,why) if kept else None
        if kept and not first:
            owner._patch(did,continue_refused=(why or ['?'])[0])
            log=getattr(owner,'_log',None)
            if callable(log):log('warning',diagnostic_log_line(f'direct http {did} : suite refusée à {kept[0]}/{kept[1]} octets, le fichier recommence',{'transport_engine':'urllib','attempt_url':safe_url,'failure_detail':(why or ['?'])[0]}))
        with (first or opener(req)) as response:
            total=kept[1] if first else int(response.headers.get('Content-Length') or 0);content_type=str(response.headers.get('Content-Type') or '').lower()
            try:http_status=int(response.getcode() or 0)
            except Exception:http_status=0
            final_url=safe_download_url(getattr(response,'geturl',lambda:url)() or url)
            owner._patch(did,http_status=http_status,resolved_url=final_url,content_type=content_type[:160],content_length=total,
                         progress_indeterminate=not bool(total),diagnostic_stage='http-body',failure_kind='',failure_detail='',continued_from=kept[0] if first else 0)
            if 'text/html' in content_type or 'application/xhtml' in content_type:
                raise RuntimeError(tr('Le lien direct renvoie une page web au lieu du fichier — choisir un autre miroir ou une version Torrent', 'The direct link returns a web page instead of the file — choose another mirror or a Torrent version'))
            from .download_room import refusal,claim,running_low;no_room=refusal(target,total,kept[0] if first else 0)   # The server's size, not the announced one
            if no_room:raise RuntimeError(no_room)
            claim(target,total)   # What the other downloads on this disk still have to write is counted
            file_out=owner.user.open_binary(target,append=bool(first),mode=0o600) if owner.user else open(target,'ab' if first else 'wb')
            done=kept[0] if first else 0;sample_t=time.monotonic();sample_done=done;asked=0.0;tag=kept[2] if first else resume.validator(response.headers)
            if not first:hold.note(owner,target,total,tag)
            def reopen(offset,count):
                # The rest of a file cut before its end: see download_http_resume.
                following=resume.rest(opener,url,request_headers,offset,total,tag)
                owner._patch(did,resumed=count if following else 0,resume_refused=not following)
                log=getattr(owner,'_log',None)
                if callable(log):log('warning',diagnostic_log_line(f'direct http {did} coupé à {offset}/{total} octets',{'transport_engine':'urllib','attempt_url':safe_url,'failure_detail':f'reprise {count} acceptée' if following else 'reprise refusée par le serveur'}))
                return following
            def wait(seconds):
                until=time.monotonic()+seconds
                while time.monotonic()<until:
                    if owner.shutdown_requested(runtime_token):raise DownloadInterrupted(tr('Téléchargement interrompu par le rechargement du Catalogue', 'Download interrupted by the reload of the Catalog'))
                    hold.stop_asked(owner,did)
                    time.sleep(min(CANCEL_CHECK_S,seconds))
            with file_out as out:
                if total:owner._patch(did,size=total,downloaded=done,dlspeed=0,eta=0,last_progress_at=int(time.time()))
                for chunk in resume.chunks(response,total,reopen,wait,start=done):
                    if owner.shutdown_requested(runtime_token):raise DownloadInterrupted(tr('Téléchargement interrompu par le rechargement du Catalogue', 'Download interrupted by the reload of the Catalog'))
                    now=time.monotonic()
                    # The state file is read twice a second at most, not once per mebibyte received (50 times a
                    # second on a fast link): a cancellation is seen within half a second.
                    if now-asked>=CANCEL_CHECK_S:
                        asked=now
                        try:hold.stop_asked(owner,did)  # Before the block is written: the file ends where the rest is asked from.
                        except DownloadInterrupted:owner._patch(did,downloaded=done,dlspeed=0,eta=0);raise  # Held: what is on disk, to the byte.
                    out.write(chunk);out.flush();done+=len(chunk)   # Blocks of one network read: on disk as they come, the file always holds ``done``
                    pause=RATE.delay(len(chunk))   # The speed chosen for while a game runs, shared by every direct download
                    if pause:
                        try:wait(pause)
                        except DownloadInterrupted:owner._patch(did,downloaded=done,dlspeed=0,eta=0);raise   # held while waiting: what is on disk, to the byte
                    now=time.monotonic();elapsed=max(.001,now-sample_t)
                    if elapsed>=.5 or (total and done>=total):
                        low=running_low(target)
                        if low:owner._patch(did,downloaded=done,dlspeed=0,eta=0);raise RuntimeError(low)
                        speed=max(0,int((done-sample_done)/elapsed));eta=int(max(0,(total-done)/speed)) if total and speed>0 else 0
                        pct=int(done*100/total) if total else last
                        # One write for the bytes and the percentage: the percentage had a write of its own at each point.
                        owner._patch(did,downloaded=done,size=total,dlspeed=speed,eta=eta,last_progress_at=int(time.time()),**({'progress':pct} if total and pct!=last else {}))
                        sample_t=now;sample_done=done
                        if total and pct!=last:
                            last=pct
                            if on_progress:
                                try:on_progress(pct)
                                except Exception:pass
                if done and (owner.get(did) or {}).get('downloaded')!=done:
                    elapsed=max(.001,time.monotonic()-sample_t);speed=max(0,int((done-sample_done)/elapsed))
                    owner._patch(did,downloaded=done,size=total,dlspeed=speed,eta=0,last_progress_at=int(time.time()))
            # urllib's chunked ``read(size)`` can reach EOF without raising
            # IncompleteRead even when Content-Length announced more bytes. Never mark
            # a truncated game archive complete merely because the socket closed cleanly.
            if total and done != total:
                raise RuntimeError(tr(f'Téléchargement incomplet : {done}/{total} octets reçus', f'Incomplete download: {done}/{total} bytes received'))
            if done <= 0:
                raise RuntimeError(tr('Téléchargement vide : aucun octet reçu', 'Empty download: no byte received'))
            owner._patch(did,diagnostic_stage='http-complete')
            log=getattr(owner,'_log',None)
            if callable(log):log('info',diagnostic_log_line(f'direct http {did} terminé',{
                'transport_engine':'urllib','attempt_url':safe_url,'resolved_url':final_url,'http_status':http_status,
                'failure_detail':f'{done} octets reçus' if done else 'réponse vide',
            }))
    except (DownloadInterrupted,DownloadCancelled):
        raise
    except Exception as exc:
        details=exception_diagnostic(exc,url,stage=(owner.get(did) or {}).get('diagnostic_stage') or 'http')
        # Preserve response metadata already captured before a content/body failure.
        current=owner.get(did) or {}
        for key in ('http_status','resolved_url','content_type','content_length'):
            if current.get(key) not in (None,'') and key not in details:details[key]=current.get(key)
        owner._patch(did,**details)
        log=getattr(owner,'_log',None)
        if callable(log):log('error',diagnostic_log_line(f'direct http {did} échec',{'transport_engine':'urllib',**details}))
        raise
    finally:
        from .download_room import release;release(target)   # Ended, failed or held, it no longer counts for the others
