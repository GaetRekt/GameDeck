"""Explicit retry of a failed public HTTP job, preserving its source and staging."""
from pathlib import Path
import re
import time
from .safety import safe_filename
from .torrent_direct_state import persistent_direct_parts,direct_candidate_urls,validate_direct_url
from .download_checksum import verifiable_checksum
from .i18n import tr


def retry_public(pipe,jid):
    if not isinstance(jid,str) or not re.fullmatch(r'[A-Za-z0-9-]{1,100}',jid):
        return {'ok':False,'error':tr('Identité du transfert invalide', 'Invalid transfer identity')}
    from .direct_dns_failure import still_unresolved   # Not the same attempt while the DNS still fails
    refused=still_unresolved(pipe.get(jid,False))   # asked before the lock: a DNS answer may take seconds
    if refused:return {'ok':False,'error':refused}
    with pipe._direct_lock:
        job=pipe.get(jid,False)
        if not job or job.get('type')!='direct' or job.get('status')!='error':
            return {'ok':False,'error':tr('Seul un téléchargement direct en erreur peut être relancé', 'Only a direct download in error can be started again')}
        if pipe.installer.downloads.shutdown_requested():
            return {'ok':False,'error':tr('Le Catalogue s’arrête ; réessayer après son rechargement', 'The Catalog is stopping; try again after it reloads')}
        thread=pipe._direct_threads.get(jid)
        if thread and thread.is_alive():
            return {'ok':False,'error':tr('La tentative précédente se termine encore ; réessayer dans un instant', 'The previous attempt is still ending; try again in a moment')}
        parts=job.get('direct_parts')
        if not isinstance(parts,list) or not 1<=len(parts)<=256 or any(not isinstance(p,dict) for p in parts):
            return {'ok':False,'error':tr('Méthode incomplète ; choisir de nouveau la source depuis la fiche du jeu', 'Incomplete method; choose the source again from the game page')}
        safe,private=persistent_direct_parts(parts)
        if private or job.get('direct_resume_requires_source') or safe!=parts:
            return {'ok':False,'error':tr('Lien privé ou temporaire : choisir de nouveau la source depuis la fiche du jeu', 'Private or temporary link: choose the source again from the game page')}
        if any(validate_direct_url(url)!=url or ' ' in url for p in safe for url in direct_candidate_urls(p)):
            return {'ok':False,'error':tr('Lien public invalide ; choisir de nouveau la méthode', 'Invalid public link; choose the method again')}
        if any(p.get('checksum') and verifiable_checksum(p['checksum'])!=p['checksum'] for p in safe):
            return {'ok':False,'error':tr('Empreinte de volume invalide ; choisir de nouveau la méthode', 'Invalid volume fingerprint; choose the method again')}
        names=[p['filename'] for p in safe]
        if any(not name or safe_filename(name)!=name for name in names) or len(set(n.casefold() for n in names))!=len(names):
            return {'ok':False,'error':tr('Volumes incohérents ; choisir de nouveau la méthode', 'Inconsistent volumes; choose the method again')}
        save=pipe._staging_dir(job);expected=Path(pipe.root)/jid
        if save is None or save!=expected or save.is_symlink():
            return {'ok':False,'error':tr('Dossier de travail non vérifié ; aucun fichier modifié', 'Work folder not verified; no file changed')}
        try:pipe._validate_update_identity(job)
        except Exception:
            return {'ok':False,'error':tr('Identité du jeu ou de la mise à jour modifiée ; reprendre depuis sa fiche', 'Identity of the game or the update changed; start again from its page')}
        pipe._patch(jid,status='queued',state='queued',error='',current_download_id='',
                    failure_kind='',failure_detail='',failure_stage='',http_status=None,direct_dns_hosts=[],
                    install_message=tr('Reprise du téléchargement direct demandée', 'Direct download resume requested'),retry_requested_at=int(time.time()))
        if not pipe._start_direct_worker(jid):
            return {'ok':False,'queued':True,'error':tr('Le Catalogue s’arrête ; la reprise reste en attente', 'The Catalog is stopping; the resume stays pending')}
        return {'ok':True,'queued':True,'reused':True,'job_id':jid}
