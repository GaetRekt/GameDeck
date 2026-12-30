"""One automatic attempt for a newly confirmed catalog installation, never legacy jobs."""
import time
from ..core.redaction import redact_text
from ..core.runtime_metrics import count, span
from ..core.i18n import tr


def _say_refusal(pipeline, job_id, result):
    """What the automatic attempt answered is written on the line. A 12 GB installer
    of a form GameDeck did not handle stayed at « prêt » with no word of why, and nothing said that it had been tried."""
    error=str(result.get('error') or '').strip()
    if not error or any(result.get(k) for k in ('deferred','needs_selection','awaiting_finalize','installing','room_short')):return
    job=pipeline.get(job_id, False) or {}
    if job.get('status')=='ready' and not job.get('error'):
        pipeline._patch(job_id, error=error, install_message=tr('Installation automatique impossible', 'Automatic install failed'))


def continue_requested_install(app, job_id):
    if app is None:return {'ok':False, 'deferred':True}
    pipeline=app.torrent_pipeline
    if not pipeline._automatic_lock.acquire(blocking=False):
        from ..core.install_memory import say_queued;say_queued(pipeline, job_id)  # Another automatic one runs
        return {'ok':True, 'deferred':True, 'queued':True}
    claimed=False
    def stopped():
        stop=getattr(app, '_maintenance_stop', None)
        return bool(stop is not None and stop.is_set()) or app.downloads.shutdown_requested()
    try:
        if stopped() or app._hold_new_torrents():return {'ok':True, 'deferred':True}
        from ..core.install_memory import held_during_game
        if held_during_game(app, pipeline, job_id):return {'ok':True, 'deferred':True, 'after_game':True}
        from ..core.install_memory import say_waiting, short_during_game;free=short_during_game(app)
        if free is not None:say_waiting(pipeline, job_id, free);return {'ok':True, 'deferred':True, 'memory_free':free}  # The amount said
        from ..core.install_memory import retry_short, say_retry_waiting
        short=retry_short(pipeline.get(job_id, False) or {})  # Stopped by the lack of memory, tried again when it is back
        if short is not None:say_retry_waiting(pipeline, job_id, short);return {'ok':True, 'deferred':True, 'memory_free':short}
        from ..core.install_room_wait import room_short, say_room_waiting
        room=room_short(pipeline.get(job_id, False) or {})  # An extraction that did not fit: started again once the disk has the room
        if room is not None:say_room_waiting(pipeline, job_id, room);return {'ok':True, 'deferred':True, 'room_free':room}
        rows=pipeline.store.load()
        # A finished row never counts as an unpacking in progress, whatever it still says (a console: a job
        # cancelled during its unpacking kept the mark, and the next game waited at « prêt » for ever).
        # A setup waiting to be finished holds the queue only while it still runs; the line names the one.
        from ..core.install_memory import holds_queue
        blocker=next((j for j in rows if j.get('id')!=job_id and holds_queue(j)), None)
        if blocker is not None:
            from ..core.install_memory import say_queued;say_queued(pipeline, job_id, blocker)  # The line says it waits its turn
            return {'ok':True, 'deferred':True, 'queued':True, 'blocked_by':str(blocker.get('id') or '')}
        def claim(rows):
            nonlocal claimed
            for job in rows:
                if job.get('id')!=job_id:continue
                if job.get('auto_install_requested') is True and not job.get('auto_install_attempted_at') and job.get('status')=='ready':
                    job.update(auto_install_starting=True, auto_install_attempted_at=time.time())
                    if job.get('install_queued'):job.update(install_queued=False, install_message='', install_blocked_by=None)  # its turn has come
                    claimed=True
        pipeline.store.mutate(claim)
        if not claimed:return {'ok':True, 'skipped':True}
        if stopped():
            pipeline._patch(job_id, auto_install_attempted_at=0)
            return {'ok':True, 'deferred':True}
        pipeline._automatic_stopping = stopped
        count('installation.automatic_attempt')
        with span('installation.automatic'):
            result=app._torrent_result(job_id, pipeline.install(job_id, automatic=True))
        if not result.get('ok'):count('installation.automatic_intervention');_say_refusal(pipeline, job_id, result)
        return {k:result[k] for k in ('ok','installing','needs_selection','awaiting_finalize','error','room_short') if k in result}
    except Exception as exc:
        count('installation.automatic_error')
        return {'ok':False, 'error':redact_text(exc)}
    finally:
        try:
            if claimed:pipeline._patch(job_id, auto_install_starting=False)
        finally:pipeline._automatic_lock.release()


def after_room_freed(app):
    """After an uninstallation: a line waiting for room is looked at at once, in the background — not at the next reading of
    the transfers. Only the lines the freed room now lets start are tried, one after the other."""
    import threading
    pipeline=getattr(app, 'torrent_pipeline', None)
    if pipeline is None:return None
    def run():
        from ..core.install_room_wait import room_short, waits_for_room
        try:
            for job in list(pipeline.store.load()):
                if waits_for_room(job) and room_short(job) is None:
                    continue_requested_install(app, str(job.get('id') or ''))
        except Exception as exc:
            try:app.logs.add('warning', 'room after uninstall: '+redact_text(exc))
            except Exception:pass
    worker=threading.Thread(target=run, daemon=True, name='gamedeck-room-freed')
    worker.start()
    return worker
