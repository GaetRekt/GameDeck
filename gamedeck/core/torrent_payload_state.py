"""Physical payload reconciliation for completed GameDeck transfer jobs.

A persisted ``ready`` state is only a hint: users may remove the staging files,
qBittorrent may be cleaned externally, or a mount may disappear.  These helpers keep
that stale JSON state from advertising an installation step that cannot possibly work.
"""
from pathlib import Path
import shutil
from .transport_uri import torrent_btih
from .i18n import tr


def _nonempty(path):
    try:
        p=Path(path)
        if not p.exists():return False
        if p.is_file():return p.stat().st_size>0
        return next(p.iterdir(),None) is not None
    except (OSError,StopIteration):return False


def payload_present(job):
    """Return whether a ready/selection job still owns usable bytes on disk."""
    job=job or {};save_raw=str(job.get('save_path') or '');save=Path(save_raw) if save_raw else None
    # An extracted tree is the payload once the volumes it came from were cleaned: it is looked at first.
    extracted=str(job.get('extracted_root') or '')
    if extracted and _nonempty(extracted):return True
    parts=[str(x) for x in (job.get('part_files') or []) if str(x)]
    if parts and save:
        return all(_nonempty(save/name) for name in parts)
    content=str(job.get('content_path') or '')
    if content:return _nonempty(content)
    name=str(job.get('name') or '')
    if save and name and _nonempty(save/name):return True
    return bool(save and _nonempty(save))


def _detach_stale_torrent(pipe,job):
    if str(job.get('type') or '')!='torrent' or not job.get('hash'):return
    try:pipe.qbit.client().delete(job['hash'],False)
    except Exception as exc:pipe._log('warning',f"payload missing · qBittorrent detach {job.get('id')}: {exc}")


WAITING={'ready','needs-selection'}


def _being_cancelled(pipe,jid):
    return jid in (getattr(pipe,'_cancelling',None) or ())


def _flag(pipe,jid,patch):
    """Mark a job only if it is still waiting on its files when the mark is written.

    Measured on a console: a cancel removed the files of a « ready » job while a poll held an older
    list of the jobs; the poll then wrote « Fichiers téléchargés introuvables » over the cancel's « Annulé »."""
    done=[]
    def fn(rows):
        for row in rows:
            if row.get('id')==jid and str(row.get('status') or '') in WAITING and not _being_cancelled(pipe,jid):
                row.update(patch);done.append(jid)
    pipe.store.mutate(fn)
    return bool(done)


def reconcile_payload_presence(pipe,rows):
    """Turn stale ready jobs into retryable errors when their files vanished."""
    missing=[]
    # An install holds the job lock while it moves the payload out of staging
    # (portable payloads keep status=ready during that move). A concurrent UI poll must
    # not flag that job payloadMissing nor detach it from qBittorrent mid-install.
    lock=getattr(pipe,'_busy_lock',None);busy=set()
    if lock is not None:
        with lock:busy=set(getattr(pipe,'_busy',()) or ())
    for job in list(rows or []):
        if str(job.get('status') or '') not in WAITING:continue
        if str(job.get('id') or '') in busy or _being_cancelled(pipe,job.get('id')):continue
        if payload_present(job):continue
        missing.append(job)
    if not missing:return rows
    for job in missing:
        msg=tr('Fichiers téléchargés introuvables — retélécharger le jeu depuis la fiche.', 'Downloaded files not found — download the game again from its page.')
        if not _flag(pipe,job.get('id'),dict(status='error',state='payloadMissing',progress=0,dlspeed=0,eta=0,
                    error=msg,install_message=tr('Fichiers téléchargés supprimés ou inaccessibles', 'Downloaded files deleted or unreachable'),payload_missing=True,content_path='')):continue
        _detach_stale_torrent(pipe,job)
        pipe._log('warning',f"payload missing {job.get('id')}: {job.get('title') or 'GameDeck'}")
    return pipe.store.load()



def _cancelled_download_complete(job):
    """True only when a cancelled job still owns a complete download in staging."""
    job=job or {};content_raw=str(job.get('content_path') or '');save_raw=str(job.get('save_path') or '')
    content=Path(content_raw) if content_raw else None;save=Path(save_raw) if save_raw else None
    size=int(job.get('size') or 0)
    try:
        # Single-file torrents such as LinuxRuleZ YSI are strongest: compare the real
        # file length with qBittorrent's completed payload size instead of trusting a
        # stale persisted 100% flag.
        if content and content.is_file() and size>0:return content.stat().st_size>=size
    except OSError:return False
    try:complete=float(job.get('progress') or 0)>=99.9 and int(job.get('amount_left') or 0)<=0
    except (TypeError,ValueError):complete=False
    return bool(complete and ((content and _nonempty(content)) or (save and _nonempty(save))))


def reusable_payload(pipe,predicate):
    """Recover only complete local bytes; partial/live transfers are never install payloads."""
    recoverable={'ready','needs-selection','error','failed','cancelled','torrent-error'}
    for job in reversed(pipe.store.load()):
        if not predicate(job):continue
        status=str(job.get('status') or '')
        if status not in recoverable:continue
        if status=='cancelled' and job.get('staging_release'):continue   # Cancelled with its files: they are being given back (staging_release)
        present=payload_present(job) if status in {'ready','needs-selection','error'} else _cancelled_download_complete(job)
        if not present:continue
        if status not in {'ready','needs-selection'}:
            return pipe._patch(job.get('id'),status='ready',state='ready',error=None,payload_missing=False,progress=100,
                               dlspeed=0,eta=0,amount_left=0,extracting=False,install_progress=0,install_stage='',local_payload_recovered=True,
                               install_message=tr('Fichier local retrouvé · prêt à reprendre l’installation', 'Local file found · ready to resume the installation')) or job
        return pipe._patch(job.get('id'),local_payload_recovered=True,qbit_missing=False) or job
    return None


def cleanup_duplicate_payloads(pipe, job):
    """Drop obsolete staging siblings for the same catalog+BTIH after a committed install."""
    job=job or {};cid=str(job.get('catalog_id') or '');btih=torrent_btih(job.get('hash') or '')
    if not cid or not btih:return 0
    from .install_cancel import holds_a_game;cleaned=0
    for other in list(pipe.store.load() or []):
        if str(other.get('id') or '')==str(job.get('id') or '') or str(other.get('catalog_id') or '')!=cid:continue
        if torrent_btih(other.get('hash') or '')!=btih:continue
        staging=pipe._staging_dir(other)
        if staging and staging.exists() and not holds_a_game(pipe,staging):shutil.rmtree(staging,ignore_errors=True);cleaned+=1
        pipe._patch(other.get('id'),status='cancelled',state='superseded',error=None,qbit_missing=True,content_path='',install_message=tr('Doublon de staging nettoyé après installation', 'Duplicate staging cleaned after the installation'))
    if cleaned:pipe._log('info',f'cleanup duplicate staging {job.get("id")}: {cleaned}')
    return cleaned

def active_transfer(pipe,predicate):
    """Find a live duplicate while best-effort detaching stale payload-missing torrents."""
    rows=pipe.store.load()
    for job in rows:
        if predicate(job) and job.get('status')=='error' and job.get('payload_missing'):
            _detach_stale_torrent(pipe,job)
    terminal={'installed','cancelled'}
    return next((job for job in rows if predicate(job) and job.get('status') not in terminal|{'error'}),None)
