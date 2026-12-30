"""Install a verified noarch GOG payload portably; execute no installer hooks."""
import shutil
import time
from pathlib import Path
from .archive_install_progress import ArchiveInstallProgress
from .gog_payload import inspect_gog_payload
from .torrent_shared import _slim
from .i18n import tr


def install_gog(pipe, job, selected):
    plan=inspect_gog_payload(selected)
    if not plan:raise RuntimeError(tr('Profil GOG non pris en charge : aucun script lancé, fichier conservé.', 'GOG profile not supported: no script started, file kept.'))
    final=pipe._fresh_dest(job)
    work=final.parent/('.gd-gog-'+job['id']);from .extract_leftovers import noted;noted(pipe,job,final.parent)
    if work.exists():raise RuntimeError(tr('Staging GOG déjà présent : vérifier la tentative précédente.', 'GOG staging already there: check the previous attempt.'))
    pipe._ensure_dir(work)
    try:
        pipe._trace_install(job['id'],'gog-extract-plan','Profil GOG noarch vérifié ; extraction portable',installer=selected,unpacked_bytes=plan['unpacked_bytes'])
        with ArchiveInstallProgress(pipe,job,Path(selected)) as progress:
            pipe._patch(job['id'],install_kind='gog',installer_format=plan['format'],installer_profile=plan['profile'])
            checked=[0.0]
            def check_cancel():
                if time.monotonic()-checked[0]<.25:return
                checked[0]=time.monotonic()
                if (pipe.get(job['id'],False) or {}).get('status')=='cancelled':raise RuntimeError(tr('Installation GOG annulée', 'GOG installation cancelled'))
            def tracked(pct):check_cancel();progress(pct)
            def counted(done,total):check_cancel();progress.on_bytes(done,total)
            tracked.on_bytes=counted
            pipe._extract_zip(selected,work,progress=tracked)
            pipe._check_tree(work)
        st=Path(selected).stat()
        if [st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns]!=plan['stat']:raise RuntimeError(tr('L’installeur GOG a changé pendant la lecture', 'The GOG installer changed while it was read'))
        if (pipe.get(job['id'],False) or {}).get('status')=='cancelled':raise RuntimeError(tr('Installation GOG annulée', 'GOG installation cancelled'))
        payload=work/'data/noarch';start=payload/'start.sh'
        if not start.is_file() or start.is_symlink():raise RuntimeError(tr('Lanceur GOG introuvable après extraction', 'GOG launcher not found after extraction'))
        if plan.get('split'):  # What the installer's own script would do, without running it
            from .gog_split import join
            pipe._patch(job['id'],install_message=tr('Assemblage des fichiers découpés · ', 'Joining split files · ')+', '.join(Path(x['target']).name for x in plan['split'])[:80])
            pipe._trace_install(job['id'],'gog-split-join','Fichiers découpés assemblés comme le ferait le script de l’installeur',files=[x['target'] for x in plan['split']])
            join(payload,plan['split'],check_cancel)
        pipe._patch(job['id'],install_stage='scan',install_progress=96,install_progress_indeterminate=False,
                    install_speed=0,install_eta='',install_eta_seconds=0,install_message=tr('Extraction GOG terminée · vérification et placement', 'GOG extraction finished · checking and placing'))
        pipe._place_tree(job,payload,final,label='gog-portable-update')
        analysis=pipe.analyzer.analyze(final,job.get('recipe'),title=job.get('identity_title') or job.get('title'))
        updated=pipe._patch(job['id'],analysis=_slim(analysis),extracted_root=str(final),extracting=False) or job
        pipe._make_exec(final/'start.sh')
        from .native_direct_start import direct_start   # Trine 2 opened a settings window that needs a mouse
        result=pipe._register(updated,direct_start(final) or final/'start.sh','native',final)
        pipe._trace_install(job['id'],'gog-complete','Fichiers GOG installés ; lancement du jeu non testé',install_dir=final)
        # The three installers tried stayed in the staging folder once their games were installed — 5.2 GB
        # beside the 10 GB of Project Zomboid. As for an archive, the payload goes unless it is a torrent kept to seed.
        if result.get('ok') and not pipe._keep_payload(job):
            from .payload_extras import report;report(pipe,{**job,'install_dir':str(final)},selected)  #
            pipe._drop_torrent(job,False)
            if pipe._cleanup_staging(job):pipe._trace_install(job['id'],'cleanup','Installeur GOG retiré après installation')
        return result
    except Exception as exc:
        pipe._trace_install(job['id'],'gog-error','Installation GOG non aboutie ; payload conservé',error=str(exc))
        if (pipe.get(job['id'],False) or {}).get('status')=='cancelled':return {'ok':False,'cancelled':True}
        raise
    finally:
        shutil.rmtree(work,ignore_errors=True)
