"""Extraction orchestration shared by Direct/Torrent and every archive provenance."""
import shutil, subprocess  # noqa: F401 — subprocess: the seam the cancel test patches (install_scope starts the tool)
from .archive_install_progress import ArchiveInstallProgress
from .torrent_direct_retry import cancelled as _cancelled
from .torrent_install_trace import archive_engine_hint
from .i18n import tr


class InstallCancelled(RuntimeError):
    """The user cancelled while the archive was being unpacked: nothing more is done for this job."""


def extract_candidate(pipeline, job, selected, work):
    """Measured on a console: cancelled during « Décompression », the unpacking went on and the game was
    installed. The tool is now a process the cancel can stop, and a cancelled job goes no further, its files removed."""
    jid = job['id'];engine_used=None
    from .install_scope import memory_verdict, scoped_calls;start, run, scopes = scoped_calls(pipeline.user, jid)  # Its own unit, never Decky's
    def tracked(*args, **kwargs):
        with pipeline._install_lock:proc = pipeline._install_processes[jid] = start(*args, **kwargs)
        return proc
    try:
        with ArchiveInstallProgress(pipeline, job, selected) as progress:
            password = pipeline._archive_password_for(job, selected)
            kwargs = dict(progress=progress, popen=tracked)
            ensure=getattr(pipeline,'ensure_archive_tool_cb',None)
            if callable(ensure):
                def prepare():
                    nonlocal engine_used
                    progress.prepare_tool(True)
                    try:
                        result=ensure();engine_used=result.get('path');return result
                    finally:progress.prepare_tool(False)
                kwargs['ensure_seven']=prepare
            if password:
                pipeline._trace_install(jid, 'archive-password-policy', 'Mot de passe fourni par la politique de source',
                                        archive=selected, source=job.get('origin_source') or 'Online-Fix')
                kwargs['password'] = password
            from .opaque_volumes import extracted;from .archive_below import unfolded;unfolded(selected, work, lambda: _cancelled(pipeline, jid)) or extracted(pipeline, job, selected, lambda archive: pipeline._safe_extract(archive, work, run, **kwargs))  # A script followed by its tar
        if _cancelled(pipeline, jid):raise InstallCancelled(tr('Installation annulée', 'Installation cancelled'))
        pipeline._patch(jid, install_stage='scan', install_stage_progress=None, install_progress=96,
                        install_progress_indeterminate=True, install_speed=0, install_eta='', install_eta_seconds=0,
                        install_message=tr('Décompression terminée · recherche du lanceur', 'Unpacking finished · looking for the launcher'))
        pipeline._trace_install(jid, 'extract-done', 'Décompression terminée', archive=selected,
                                extracted_to=work, engine=engine_used or archive_engine_hint(selected))
    except Exception as error:
        stopped = isinstance(error, InstallCancelled) or _cancelled(pipeline, jid)
        from .install_memory import unpacking_stopped;unpacking_stopped(pipeline, jid, scopes, stopped, selected, work, error)
        pipeline._trace_install(jid, 'extract-cancelled' if stopped else 'extract-error', 'Décompression arrêtée par l’annulation' if stopped else 'Échec de la décompression',
                                archive=selected, temp_dir=work, error=str(error))
        shutil.rmtree(work, ignore_errors=True)
        if stopped and not isinstance(error, InstallCancelled):raise InstallCancelled(tr('Installation annulée', 'Installation cancelled')) from error
        from .install_room_wait import RoomShort;from .extract_room import noted
        if not stopped and isinstance(error, OSError) and getattr(error, 'errno', None) == 28 and noted(work)[0]:
            raise RoomShort(tr('Disque plein pendant l’extraction', 'Disk full during the extraction'), *noted(work), work, during=True) from error   # zip/tar written in-process
        raise
    finally:
        memory_verdict(scopes)
        with pipeline._install_lock:pipeline._install_processes.pop(jid, None)
