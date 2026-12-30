"""One owned diagnostic job; short status calls preserve all original checks."""
import asyncio
import time
from ..core.redaction import redact_text
from ..core.runtime_metrics import count
from .target_smoke_run import run_target_smoke
from ..core.i18n import tr


def _status(app):
    task=getattr(app,'_target_smoke_task',None)
    progress=dict(getattr(app,'_target_smoke_progress',{}) or {})
    out={'ok':True,'phase':'idle' if task is None else 'running','pending':bool(task and not task.done()),
         'elapsed_ms':max(0,int(((getattr(app,'_target_smoke_finished',None) or time.monotonic())-getattr(app,'_target_smoke_started',time.monotonic()))*1000)),**progress}
    if task and task.done():
        if task.cancelled():out.update(phase='cancelled',pending=False)
        elif task.exception():out.update(ok=False,phase='error',pending=False,error=redact_text(task.exception())[:500])
        else:out.update(phase='done',pending=False,result=task.result())
    return out


async def target_smoke_job(app, mode='wait'):
    if mode not in ('wait','start','status'):return {'ok':False,'error':tr('Mode diagnostic inconnu', 'Unknown diagnostic mode')}
    if mode=='status':
        count('diagnostic.status_queries');return _status(app)
    stop=getattr(app,'_maintenance_stop',None)
    if stop and stop.is_set():return {'ok':False,'error':tr('Le Catalogue est en cours d’arrêt', 'The Catalog is shutting down')}
    task=getattr(app,'_target_smoke_task',None)
    if task is None or task.done():
        count('diagnostic.jobs_started')
        app._target_smoke_started=time.monotonic()
        app._target_smoke_finished=None
        app._target_smoke_progress={'stage':'scheduled','done':0,'total':0}
        task=asyncio.create_task(run_target_smoke(app),name='gamedeck-target-smoke')
        app._target_smoke_task=task
        def settled(done):
            if getattr(app,'_target_smoke_task',None) is done:app._target_smoke_finished=time.monotonic()
            if not done.cancelled():done.exception()  # Retrieve a late failure even without an open UI.
        task.add_done_callback(settled)
    else:count('diagnostic.start_coalesced')
    if mode=='wait':return await asyncio.shield(task)  # Historical CLI/RPC contract.
    return _status(app)
