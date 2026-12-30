"""Explicit recovery after acquiring missing helper Python; never a polling/restart loop."""
import asyncio


async def _ready(app):
    from .launch_modes import start_launch_modes
    app.dependencies._check_running()
    current=getattr(app,'launch_modes',None)
    if current and current.active:return True
    if current and current.stopping:return False
    if current and current.task and not current.task.done():
        try:await asyncio.wait_for(asyncio.shield(current.task),3)
        except asyncio.TimeoutError:return False
        if current.active:return True
    if current:await current.stop()
    app.dependencies._check_running()
    current=start_launch_modes(app)
    try:await asyncio.wait_for(asyncio.shield(current.task),3)
    except asyncio.TimeoutError:return False
    return current.active


async def ensure_ready(app):
    current=getattr(app,'launch_modes',None)
    if current and current.active:return True
    task=getattr(app,'_community_modes_ready',None)
    if task is None or task.done():
        task=asyncio.create_task(_ready(app),name='gamedeck-community-modes-ready')
        app._community_modes_ready=task
        task.add_done_callback(lambda t:None if t.cancelled() else t.exception())
    try:return await asyncio.shield(task)
    except (RuntimeError,OSError):return False
