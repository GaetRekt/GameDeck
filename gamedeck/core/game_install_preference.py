"""Snapshot the user's post-download policy once per explicit installation request."""
import asyncio
from .i18n import tr

async def download_policy(app, extra, item):
    getter=getattr(getattr(app,'settings',None),'get',None)
    settings=await asyncio.to_thread(getter) if callable(getter) else {}
    settings=settings if isinstance(settings,dict) else {}
    extra=extra if isinstance(extra,dict) else {}
    local_only=item.get('kind') in {'local','generated-demo'}
    only=extra.get('download_only') is True or (not local_only and settings.get('games_auto_install',True) is False)
    return {'download_only':only,'auto_install_requested':not only and extra.get('auto_install_requested') is True}

def download_only_error(item, policy):
    if policy['download_only'] and item.get('kind') not in {'torrent','http'}:
        return {'ok':False,'code':'download_only_unsupported',
                'error':tr("Cette source ne sépare pas téléchargement et installation. Activer l’installation automatique ou choisir une méthode fichier/torrent.", 'This source does not separate download and install. Turn automatic install on or choose a file/torrent method.')}
    return None

async def resume_reused_payload(app, result, policy):
    if policy['download_only'] or not result.get('ok') or not result.get('reused_payload') or not result.get('job_id'):
        return result
    analyzed=await asyncio.to_thread(app.torrent_pipeline.analyze,result['job_id'])
    rec=(analyzed.get('analysis') or {}).get('recommended') if analyzed.get('ok') else None
    if rec and rec.get('kind') in {'linux-installer','linux-installer-gog'}:
        resumed=await asyncio.to_thread(app.torrent_pipeline.install,result['job_id'],rec.get('relative') or '',rec.get('runner') or 'auto','')
        if resumed.get('installing') or not resumed.get('ok'):
            return {**result,**resumed,'queued':bool(resumed.get('installing')),'reused_payload':True,'torrent_job':resumed.get('job') or result.get('torrent_job')}
    return result
