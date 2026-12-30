"""Verified qBittorrent cleanup for GameDeck-owned staging torrents.

The old flow issued ``deleteFiles=false`` and immediately removed staging with
``rmtree(ignore_errors=True)``. qBittorrent can still hold an open payload at that
point, and a failed/late WebAPI delete was never verified. That left terminal
GameDeck jobs seeding even though ``torrent_keep_seeding`` was OFF.

Only torrents tagged by GameDeck are reconciled automatically. Payload deletion is
allowed only for a strict child of ``TorrentStaging``; installed game directories are
never passed to qBittorrent's deleteFiles flag.
"""
from __future__ import annotations

import shutil
import time
from pathlib import Path

from .redaction import redact_text
from .safety import is_within
from .i18n import tr

_GAMEDECK_TAG = 'gamedeck_'
_TERMINAL = {'installed', 'cancelled'}


def _safe_staging(pipe, raw):
    raw = str(raw or '').strip()
    if not raw:
        return None
    p = Path(raw)
    if not is_within(p, pipe.root, allow_equal=False):
        return None
    from .install_cancel import holds_a_game
    return None if p.exists() and holds_a_game(pipe, p) else p   # A game started from its download stays where it is


def _info(client, torrent_hash=''):
    fn = getattr(client, 'info', None)
    if not callable(fn):
        return None
    try:rows = fn(torrent_hash) if torrent_hash else fn()
    except TypeError:rows = fn()
    rows = rows if isinstance(rows, list) else []
    if torrent_hash:
        h=str(torrent_hash or '').casefold();rows=[x for x in rows if str((x or {}).get('hash') or '').casefold()==h]
    return rows


def _present(rows, torrent_hash):
    h = str(torrent_hash or '').casefold()
    return any(str(x.get('hash') or '').casefold() == h for x in (rows or []) if isinstance(x, dict))


def _wait_absent(client, torrent_hash, timeout=4.0):
    if not getattr(client,'verified_delete_observable',False) or not callable(getattr(client, 'info', None)):
        return True
    deadline = time.monotonic() + max(.2, float(timeout or 0))
    while time.monotonic() < deadline:
        if not _present(_info(client, torrent_hash), torrent_hash):
            return True
        time.sleep(.08)
    return not _present(_info(client, torrent_hash), torrent_hash)


def _remove_staging(path):
    if not path:
        return False
    if path.exists():
        shutil.rmtree(path)
    if path.exists():
        raise RuntimeError(tr(f'Staging encore présent après nettoyage : {path}', f'Staging still there after cleanup: {path}'))
    return True


def drop_torrent(pipe, job, delete_files=False, local=True):
    """Detach one qBittorrent torrent and optionally delete its managed staging.

    The qBittorrent deletion is verified before local cleanup. ``deleteFiles=true``
    is used only when qBittorrent itself reports a save path strictly below the
    GameDeck TorrentStaging root (or when the persisted job path is safe and no live
    info API is available in an older test/runtime facade).

    ``local=False``: GameDeck's own removal of the staging is left to the caller (a cancel gives the folder back once
    nothing writes in it any more: core/staging_release); qBittorrent is still asked to delete its files.
    """
    job = job or {}
    torrent_hash = str(job.get('hash') or '').strip()
    if not torrent_hash:
        if delete_files and local:
            _remove_staging(_safe_staging(pipe, job.get('save_path')))
        return {'ok': True, 'removed': False, 'payload_deleted': bool(delete_files)}
    client = pipe.qbit.client()
    live = _info(client, torrent_hash)
    safe_paths = []
    persisted = _safe_staging(pipe, job.get('save_path'))
    if persisted:
        safe_paths.append(persisted)
    unsafe_live = False
    for row in live or []:
        p = _safe_staging(pipe, row.get('save_path'))
        if p:
            safe_paths.append(p)
        elif row.get('save_path'):
            unsafe_live = True
    safe_delete = bool(delete_files and not unsafe_live and safe_paths)
    pause = getattr(client, 'pause', None)
    if callable(pause):
        try:
            pause(torrent_hash)
        except Exception:
            pass
    client.delete(torrent_hash, safe_delete)
    if not _wait_absent(client, torrent_hash):
        # One retry after stop/delete covers qBittorrent builds where delete is
        # queued behind an active I/O operation.
        if callable(pause):
            try:
                pause(torrent_hash)
            except Exception:
                pass
        client.delete(torrent_hash, safe_delete)
        if not _wait_absent(client, torrent_hash, 2.0):
            raise RuntimeError(tr('le téléchargeur garde encore le torrent après deux suppressions confirmées', 'the downloader still keeps the torrent after two confirmed deletions'))
    payload_deleted = False
    if delete_files and local:
        for path in dict.fromkeys(safe_paths):
            payload_deleted = _remove_staging(path) or payload_deleted
    return {'ok': True, 'removed': True, 'payload_deleted': payload_deleted, 'delete_files': safe_delete}


def cleanup_staging(pipe, job):
    """Delete a persisted GameDeck staging path and fail if it survives."""
    path = _safe_staging(pipe, (job or {}).get('save_path'))
    return _remove_staging(path) if path else False


def reconcile_finished_torrents(pipe):
    """Remove stale GameDeck torrents/payloads for installed or cancelled jobs.

    This also catches orphan qBittorrent entries whose GameDeck job was already
    pruned. A live non-terminal GameDeck job always wins and protects its torrent.
    """
    if bool(pipe._keep_seeding()):
        return {'ok': True, 'skipped': True, 'reason': 'keep-seeding'}
    rows = list(pipe.store.load() or [])
    client = pipe.qbit.client()
    live = _info(client)
    if live is None:
        return {'ok': False, 'error': tr('informations du téléchargeur indisponibles', 'downloader information unavailable')}
    active_tags = {str(j.get('tag') or '') for j in rows if j.get('type')=='torrent' and str(j.get('status') or '') not in _TERMINAL and j.get('tag')}
    active_hashes = {str(j.get('hash') or '').casefold() for j in rows if j.get('type')=='torrent' and str(j.get('status') or '') not in _TERMINAL and j.get('hash')}
    terminal_hashes = {str(j.get('hash') or '').casefold() for j in rows if j.get('type')=='torrent' and str(j.get('status') or '') in _TERMINAL and j.get('hash')}
    removed_hashes = set()
    removed_tags = set()
    failures = []
    for torrent in live:
        tags = {x.strip() for x in str(torrent.get('tags') or '').split(',') if x.strip()}
        gd_tags = {x for x in tags if x.startswith(_GAMEDECK_TAG)}
        h=str(torrent.get('hash') or '').casefold()
        if (not gd_tags and h not in terminal_hashes) or gd_tags & active_tags or h in active_hashes:
            continue
        pseudo = {'hash': torrent.get('hash'), 'save_path': torrent.get('save_path')}
        try:
            drop_torrent(pipe, pseudo, True)
            removed_hashes.add(str(torrent.get('hash') or '').casefold())
            removed_tags.update(gd_tags)
        except Exception as exc:
            failures.append(redact_text(exc))
    # Once the WebAPI inventory has been read successfully, terminal jobs whose
    # torrent is already absent can have their leftover staging removed safely too.
    live_hashes = {str(x.get('hash') or '').casefold() for x in (_info(client) or [])}
    cleaned_jobs = set()
    for job in rows:
        if job.get('type') != 'torrent' or str(job.get('status') or '') not in _TERMINAL:
            continue
        h = str(job.get('hash') or '').casefold()
        tag = str(job.get('tag') or '')
        if h and h in live_hashes:
            continue
        # Cleaned at an earlier start and nothing of it on the disk: neither written nor said again.
        folder = _safe_staging(pipe, job.get('save_path'))
        if job.get('payload_cleaned') and job.get('qbit_detached') and not (folder and folder.exists()):
            continue
        try:
            cleanup_staging(pipe, job)
            cleaned_jobs.add(str(job.get('id') or ''))
        except Exception as exc:
            failures.append(redact_text(exc))
    now = int(time.time())
    def mark(data):
        for job in data:
            if job.get('type') != 'torrent' or str(job.get('status') or '') not in _TERMINAL:
                continue
            h = str(job.get('hash') or '').casefold(); tag = str(job.get('tag') or '')
            if str(job.get('id') or '') in cleaned_jobs or h in removed_hashes or tag in removed_tags:
                job.update({'state': 'removed', 'dlspeed': 0, 'upspeed': 0, 'eta': 0,
                            'qbit_detached': True, 'qbit_cleanup_at': now, 'payload_cleaned': True,
                            'content_path': '', 'qbit_missing': False, 'cleanup_pending': False, 'cleanup_error': ''})
    if removed_hashes or removed_tags or cleaned_jobs:
        pipe.store.mutate(mark)
    result = {'ok': not failures, 'removed_torrents': len(removed_hashes), 'cleaned_jobs': len(cleaned_jobs), 'failures': failures[:8]}
    if removed_hashes or cleaned_jobs:
        pipe._log('info', f"qBittorrent cleanup: torrents={len(removed_hashes)} jobs={len(cleaned_jobs)} staging supprimé")
    if failures:
        pipe._log('warning', 'qBittorrent cleanup incomplet : ' + ' · '.join(failures[:3]))
    return result


def cleanup_after_commit(pipe, job):
    """Best-effort verified cleanup after the library/Steam commit already succeeded."""
    if pipe._keep_payload(job):
        return {'ok': True, 'kept': True}
    latest = pipe.get((job or {}).get('id'), False) or job or {}
    jid = str(latest.get('id') or '')
    from .payload_extras import report; report(pipe, latest)  # A fix beside the installer is said and kept first
    try:
        drop_torrent(pipe, latest, False)
        cleanup_staging(pipe, latest)
        if jid:
            pipe._patch(jid, cleanup_pending=False, cleanup_error='', qbit_detached=True,
                        payload_cleaned=True, qbit_cleanup_at=int(time.time()), state='removed',
                        dlspeed=0, upspeed=0, eta=0, content_path='')
        trace=getattr(pipe,'_trace_install',None)
        if callable(trace):trace(jid,'cleanup','Torrent qBittorrent retiré et staging nettoyé après installation',staging_dir=latest.get('save_path') or '')
        return {'ok':True}
    except Exception as exc:
        err=redact_text(exc)
        if jid:pipe._patch(jid,cleanup_pending=True,cleanup_error=err)
        pipe._log('warning',f'cleanup pending {jid}: {err}')
        return {'ok':False,'error':err,'pending':True}
