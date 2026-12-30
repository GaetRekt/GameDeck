"""A magnet asked of the debrid service in the background, followed in Téléchargements.

an earlier version asked TorBox or Real-Debrid before the install answered: a call per file, each up to 15 s, up to 256 files — longer
than the interface waits. Now the install answers at once with the game's line (« Recherche chez TorBox… »); a thread asks
the service (debrid.Debrid.resolve: four links at a time, 90 s in all, a cancel heard between calls) and hands the very
same line over:
- the service holds the torrent: the line becomes a direct download of its files (the direct lane's checks, resume,
  staging and install), same id, so the line the user looks at goes on;
- anything else: the torrent goes to qBittorrent as it always went, under the same line;
- cancelled meanwhile: nothing is added anywhere, and what the resolution left on the service is taken away.
A line still « asking » after GameDeck restarts is asked again (``resume``), never left waiting.
"""
from __future__ import annotations

import hashlib
import threading
import time
from pathlib import Path

from .redaction import redact_text
from .torrent_direct_retry import cancelled
from .i18n import tr


def asking(name: str) -> str:
    return tr(f'Recherche chez {name}…', f'Asking {name}…')


def deferred_fields(name: str, uri: str) -> dict:
    """What a torrent line carries while the service is asked (qBittorrent has nothing yet)."""
    return {'debrid_check': 'checking', 'debrid_service': name, 'debrid_magnet': uri, 'install_message': asking(name)}


def _lock(pipeline):
    return pipeline.__dict__.setdefault('_debrid_lock', threading.Lock())


def check_later(pipeline, jid) -> bool:
    """Starts the background question for this line (once)."""
    with _lock(pipeline):
        checks = pipeline.__dict__.setdefault('_debrid_checks', {})
        alive = checks.get(jid)
        if alive and alive.is_alive():
            return False
        thread = threading.Thread(target=_check, args=(pipeline, jid), daemon=True, name='gamedeck-debrid-' + str(jid)[:8])
        checks[jid] = thread
    thread.start()
    return True


def resume(pipeline, rows) -> None:
    """Lines left « asking » by an earlier GameDeck (a reload of Decky) are asked again."""
    for job in rows or []:
        if job.get('debrid_check') == 'checking' and job.get('status') == 'queued':
            check_later(pipeline, job['id'])


def _check(pipeline, jid):
    try:
        job = pipeline.get(jid, False) or {}
        magnet = str(job.get('debrid_magnet') or '')
        got = None
        if magnet and not cancelled(pipeline, jid) and getattr(pipeline, 'debrid', None) is not None:
            try:
                got = pipeline.debrid.resolve(magnet, cancelled=lambda: cancelled(pipeline, jid))
            except Exception:
                got = None
        if got and _adopt(pipeline, jid, got):
            return
        if got:
            got['release']()   # held, but not used: nothing left on the user's account
        if not cancelled(pipeline, jid):
            _as_before(pipeline, jid, magnet)
    except Exception as exc:
        pipeline._log('error', f'debrid {jid}: {redact_text(exc)}')
        if not cancelled(pipeline, jid):
            pipeline._patch(jid, status='torrent-error', debrid_check='', install_message='', error=redact_text(exc))
    finally:
        with _lock(pipeline):
            pipeline.__dict__.setdefault('_debrid_checks', {}).pop(jid, None)


def _adopt(pipeline, jid, got) -> bool:
    """The line becomes a direct download of the service's files; True once handed over (or cancelled meanwhile)."""
    from .torrent_direct import normalize_direct_parts
    from .torrent_direct_state import persistent_direct_parts
    job = pipeline.get(jid, False) or {}
    item = {**job, 'parts': [{'url': p['url'], 'filename': p['filename']} for p in got['parts']]}
    normalized, refused = normalize_direct_parts(item)
    if refused:
        return False
    persisted, requires_source = persistent_direct_parts(normalized)
    uri_id = 'direct:sha256:' + hashlib.sha256('\n'.join(x['url'] for x in normalized).encode('utf-8', 'ignore')).hexdigest()
    with pipeline._install_lock:   # the cancel asks under this lock too: it comes before (seen here) or after (a direct line)
        if cancelled(pipeline, jid):
            got['release']()
            return True
        pipeline._direct_runtime_parts[jid] = normalized
        pipeline._patch(jid, type='direct', transport='http-multipart' if len(normalized) > 1 else 'http-archive', uri=uri_id,
                        tag='', hash='', name='', status='queued', state='queued', part_files=[], direct_parts=persisted,
                        direct_resume_requires_source=requires_source, direct_completed={}, current_download_id='',
                        size=sum(int(p.get('size') or 0) for p in got['parts']), debrid_check='', debrid_service=got['service'],
                        debrid_magnet='', install_message='', last_seen_at=int(time.time()))
    pipeline._start_direct_worker(jid)
    pipeline._log('info', f'debrid: {got["service"]} holds the torrent, {len(normalized)} file(s) downloaded directly')
    return True


def _as_before(pipeline, jid, magnet):
    """The torrent to qBittorrent under the same line, as it always went."""
    job = pipeline.get(jid, False) or {}
    if not job or not magnet:
        return
    held = pipeline._hold_new()
    try:
        pipeline.qbit.client().add_url(magnet, Path(job['save_path']), job['tag'], **({'paused': True} if held else {}))
    except Exception as exc:
        from .qbit_absent import reply as qbit_absent_reply
        absent = qbit_absent_reply(pipeline) or {}
        pipeline._patch(jid, status='torrent-error', debrid_check='', install_message='',
                        error=str(absent.get('error') or 'qBittorrent : ' + redact_text(exc)))
        return
    pipeline._patch(jid, debrid_check='', debrid_magnet='', install_message='', last_seen_at=int(time.time()),
                    **({'held_for_play': True} if held else {}))
    if cancelled(pipeline, jid):   # cancelled while qBittorrent took it: taken away again
        pipeline._drop_torrent(pipeline.get(jid, False) or job, True)
        return
    if held:
        pipeline._notify_held(jid)
