from ..core.resolved_artifact import is_resolved_variant
from ..core.payload_platform import payload_platform_error
from ..core.game_install_preference import download_policy, download_only_error, resume_reused_payload
from ..core.installation_completion import record_completion
from ..core.i18n import tr
"""Install an artifact already resolved and trusted by the backend provider layer."""
import asyncio
from ..core.transport_uri import canonicalize_remote_item
from ..core.redaction import redact_text
from ..core.direct_hoster import HosterResolutionError, resolve_known_hoster_item
from .installation_content import reject_update_only_fresh_install
from ..core.catalog_common import release_matches_game
from ..core.source_identity import resolved_identity_error
async def install_resolved(app,provider,gid,item,extra=None):
    try:
        if not isinstance(item,dict) or not item:return {'ok':False,'error':'No installable artifact'}
        if blocked:=payload_platform_error(item):return blocked
        item={**item,**{k:v for k,v in (extra or {}).items() if k not in {'_expected_source_identity','payload_platforms'}}}
        identity_error=resolved_identity_error((extra or {}).get('_expected_source_identity'),item.get('source_identity'))
        if identity_error:return identity_error
        policy=await download_policy(app,extra,item);item.update(policy)
        entry=None
        cid=str((extra or {}).get('catalog_id') or '').strip()
        has_title=any(str(item.get(k) or '').strip() for k in ('source_title','title','identity_title','canonical_title'))
        if cid and has_title and getattr(app,'catalog',None):
            entry=await asyncio.to_thread(app.catalog.get,cid)
            if isinstance(entry,dict) and not release_matches_game(entry,item):
                err=tr(f"Source bloquée : « {item.get('title') or item.get('source_title') or gid} » ne correspond pas à « {entry.get('title') or cid} »", f"Source blocked: “{item.get('title') or item.get('source_title') or gid}” does not match “{entry.get('title') or cid}”")
                await asyncio.to_thread(app.logs.add,'error',f'install identity blocked before queue: {err}');return {'ok':False,'error':err,'identity_mismatch':True,'selection_rejected':True}
        from ..core.phone_links import handed  # Direct links the user obtained on a phone for this exact method replace its resolution, once.
        item=await asyncio.to_thread(handed,app,provider,gid,item)
        if str(item.get('kind') or '').casefold() in {'resolver','resolver-only'}:
            live=getattr(getattr(app,'providers',None),'providers',{}).get(provider)
            if not live or not hasattr(live,'resolve_download'):
                return {'ok':False,'error':tr('Cette source ne sait pas obtenir le lien de ce téléchargement', 'This source cannot get the link of this download')}
            item=await asyncio.to_thread(live.resolve_download,item)
        if blocked:=payload_platform_error(item):return blocked
        try:item=await asyncio.to_thread(resolve_known_hoster_item,item)
        except HosterResolutionError as exc:
            err=redact_text(exc);await asyncio.to_thread(app.logs.add,'warning',f"install {gid}: {err}");return {'ok':False,'error':err}
        pre_url=str(item.get('url') or item.get('uri') or '')
        item=canonicalize_remote_item(item);item.update(policy)
        if item.get('kind')=='metadata':
            err=('Lien non téléchargeable automatiquement (page d’hébergeur de fichiers) — choisir une version Torrent, ou télécharger le lien à la main.' if pre_url else 'No installable artifact')
            await asyncio.to_thread(app.logs.add,'warning',f"install {gid}: {err}");return {'ok':False,'error':err}
        if blocked:=download_only_error(item,policy):return blocked
        blocked=reject_update_only_fresh_install(item,extra)
        if blocked:return blocked
        from ..core.installation_title import transfer_presentation
        item=transfer_presentation(item,entry)
        if item.get('kind')=='torrent':
            result=await asyncio.to_thread(app.torrent_pipeline.enqueue,item)
            result=await resume_reused_payload(app,result,policy)
        elif (policy['download_only'] and item.get('kind')=='http') or app._http_needs_analyzed_pipeline(item):result=await asyncio.to_thread(app.torrent_pipeline.enqueue_direct,item)
        else:result=await app.installer.install(item)
        await record_completion(app,result,item)
        if result.get('ok') and not result.get('queued') and item.get('artwork'):
            game_id=(result.get('game') or {}).get('id') or item.get('id') or gid
            cache=await app.artwork.fetch(game_id,item['artwork']);result['artwork_cache']=cache
            await asyncio.to_thread(app.library.merge,game_id,{'artwork':item.get('artwork',{}),'artwork_cache':cache})
            result['game']=await asyncio.to_thread(app.library.get,game_id) or result.get('game')
        ok=result.get('ok');queued=result.get('queued')
        await asyncio.to_thread(app.logs.add,'info' if (ok or queued) else 'warning',f"install {gid}: {ok}"+('' if (ok or queued) else f" — {result.get('error') or 'échec'}"))
        if not (extra or {}).get('catalog_id'):
            await asyncio.to_thread(app.history.add,'install',status='queued' if queued else ('ok' if ok else 'error'),game_id=(result.get('game') or {}).get('id'),title=item.get('title') or gid,provider=provider,detail=result.get('error') or ('Téléchargement en file' if queued else 'Installation terminée'))
        return result
    except Exception as exc:
        err=redact_text(exc);await asyncio.to_thread(app.logs.add,'error',err)
        return {'ok':False,'error':err,**{k:getattr(exc,k) for k in ('code','retryable','retry_after') if getattr(exc,k,None) is not None}}
