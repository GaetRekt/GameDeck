"""Per-game metadata/artwork diagnostics and safe repair helpers."""
from __future__ import annotations
import asyncio
from ..core.metadata_identity import metadata_identity_report
from ..core.redaction import redact_text

_VISUAL_KEYS=('cover','header','hero','logo','icon')


def _art_keys(value):
    return sorted(k for k,v in dict(value or {}).items() if k in _VISUAL_KEYS and isinstance(v,str) and v)


class MetadataDiagnosticsMixin:
  async def catalog_metadata_diagnostic(self,catalog_id,refresh=True,repair=False):
   e=await asyncio.to_thread(self.catalog.get,catalog_id)
   if not e:return {'ok':False,'error':'Catalog entry not found'}
   ident=metadata_identity_report(e);current_art=_art_keys(e.get('artwork'));meta=dict(e.get('enrichment') or {})
   game=None
   try:
    game=next((row for row in await asyncio.to_thread(self.library.list) if str(row.get('catalog_id') or '')==str(catalog_id)),None)
   except Exception:game=None
   installation={'game':{
      'installed':bool(game),'game_id':(game or {}).get('id') or '',
      'install_dir':(game or {}).get('install_dir') or '',
      'executable':(game or {}).get('executable') or '',
      'runner':(game or {}).get('runner') or '',
      'version':(game or {}).get('version') or '',
   }}
   try:
    pipe=getattr(self,'torrent_pipeline',None)
    jobs=await asyncio.to_thread(pipe.list,False) if pipe is not None else []
    game_id=str((game or {}).get('id') or '')
    related=[j for j in jobs if str(j.get('catalog_id') or '')==str(catalog_id) or (game_id and str(j.get('installed_game_id') or j.get('update_target_game_id') or '')==game_id)]
    if related:
     summary=lambda j:pipe.install_trace_summary(j.get('id'),j) if hasattr(pipe,'install_trace_summary') else {'stage':j.get('last_install_stage'),'message':j.get('last_install_message'),'at':j.get('last_install_at')}
     latest=max(related,key=lambda j:max(int(summary(j).get('at') or 0),int(j.get('created_at') or 0),int(j.get('last_progress_at') or 0)))
     last=summary(latest)
     installation['job']={
       'id':latest.get('id') or '', 'status':latest.get('status') or '', 'type':latest.get('type') or '',
       'operation':latest.get('operation') or '', 'message':latest.get('install_message') or '',
       'staging_dir':latest.get('save_path') or '', 'content_path':latest.get('content_path') or '',
       'extracted_root':latest.get('extracted_root') or '', 'work_root':latest.get('install_work_root') or '',
       'library_root':latest.get('install_library_root') or '', 'installer_created_dir':latest.get('installer_created_dir') or '',
       'destination':latest.get('install_destination') or (game or {}).get('install_dir') or '',
       'last_stage':last.get('stage') or '', 'last_stage_message':last.get('message') or '',
       'error':redact_text(latest.get('error') or ''), 'trace':pipe.install_trace_for(latest.get('id'),40,latest) if hasattr(pipe,'install_trace_for') else list(latest.get('install_trace') or [])[-40:],
     }
   except Exception as ex:
    installation['job_error']=redact_text(ex)
   try:
    mm=getattr(self,'move_manager',None)
    if mm is not None and game:
     moves=[r for r in await asyncio.to_thread(mm.journal.load) if str(r.get('game_id') or '')==str(game.get('id') or '')]
     if moves:
      row=max(moves,key=lambda r:int(r.get('ts') or 0))
      installation['move']={k:row.get(k) for k in ('id','phase','source','dest','progress','copied_bytes','source_bytes','cancel_requested')}
   except Exception as ex:
    installation['move_error']=redact_text(ex)
   out={'ok':True,'catalog_id':catalog_id,'identity':ident,'current':{
      'artwork':current_art,'has_image':bool(current_art),'store_appid':int(e.get('store_appid') or 0),
      'steam_appid':int(e.get('steam_appid') or 0),'sgdb_game_id':e.get('sgdb_game_id') or '',
      'igdb_id':meta.get('igdb_id') or '', 'metadata_source':meta.get('metadata_source') or meta.get('match_method') or '',
      'match_score':meta.get('match_score') or meta.get('external_match_score') or 0},'installation':installation}
   await asyncio.to_thread(self.logs.add,'info',f"[metadata:game] id={catalog_id!r} title={ident['original_title']!r} normalized={ident['normalized_title']!r} aliases={ident['aliases']!r} artwork={current_art!r}")
   if installation.get('job'):
    j=installation['job'];await asyncio.to_thread(self.logs.add,'info',f"[install:diagnostic] catalog={catalog_id!r} status={j.get('status')!r} stage={j.get('last_stage')!r} staging={j.get('staging_dir')!r} work={j.get('work_root')!r} library={j.get('library_root')!r} created={j.get('installer_created_dir')!r} destination={j.get('destination')!r} extracted={j.get('extracted_root')!r} final={installation['game'].get('install_dir')!r} launcher={installation['game'].get('executable')!r}")
   if not refresh:
    out['reason']='artwork_ok' if current_art else 'not_checked';return out
   providers={};patch={};errors=[]
   try:
    steam=await self.store_metadata.suggestions(catalog_id,entry=e,use_local_index=True,bulk_fast=False)
    rows=steam.get('suggestions') or [];best=rows[0] if rows else None
    providers['steam']={'ok':bool(steam.get('ok')),'query':(best or {}).get('query') or '', 'queries':steam.get('queries') or [], 'candidates':len(rows),
      'best':{'app_id':(best or {}).get('app_id'),'name':(best or {}).get('name'),'score':float((best or {}).get('score') or 0)} if best else None,
      'reason':'provider_error' if not steam.get('ok') else ('no_candidates' if not rows else ('accepted' if float((best or {}).get('score') or 0)>=.86 else 'low_score'))}
    if repair and best and float(best.get('score') or 0)>=.96 and not e.get('store_appid'):
     aid=int(best['app_id']);patch.update({'store_appid':aid,'metadata':{'name':best.get('name') or e.get('title'),'match_method':'auto','match_score':float(best.get('score') or 0),'match_query':best.get('query') or '','matched_name':best.get('name') or ''},'artwork':self.store_metadata.cdn_artwork(aid)})
   except Exception as ex:
    errors.append('steam:'+redact_text(ex));providers['steam']={'ok':False,'reason':'provider_error','error':redact_text(ex)}
   settings=await asyncio.to_thread(self.settings.get)
   if settings.get('steamgriddb_enabled') is not False and self.steamgriddb.status().get('configured'):
    try:
     sg=await asyncio.to_thread(self.steamgriddb.resolve,dict(e),.78);score=float(sg.get('score') or 0);art=dict(sg.get('artwork') or {})
     providers['steamgriddb']={'ok':bool(sg.get('ok')),'name':sg.get('name') or '', 'game_id':sg.get('game_id'), 'score':score,
       'artwork':_art_keys(art),'queries':sg.get('query_titles') or ident['aliases'],'query':sg.get('match_query') or '', 'base_fallback':bool(sg.get('base_fallback')), 'candidates':sg.get('candidates') or [],
       'reason':'accepted' if sg.get('ok') else ('low_score' if sg.get('needs_review') else 'no_candidates'),'error':sg.get('error') or ''}
     if repair and sg.get('ok') and score>=.90:
      if art:patch['artwork']={**dict(patch.get('artwork') or {}),**art}
      if not sg.get('base_fallback') and sg.get('game_id') not in (None,''):patch['sgdb_game_id']=sg.get('game_id')
    except Exception as ex:
     errors.append('steamgriddb:'+redact_text(ex));providers['steamgriddb']={'ok':False,'reason':'provider_error','error':redact_text(ex)}
   else:providers['steamgriddb']={'ok':False,'reason':'not_configured'}
   if self.external_meta.enabled():
    try:
     ext=await asyncio.to_thread(self.external_meta.lookup,dict(e),True);await asyncio.to_thread(self.external_meta.save)  # Cache write off the loop
     if ext:
      em=dict(ext.get('metadata') or {});art=dict(ext.get('artwork') or {})
      providers[str(ext.get('source') or 'external')]={'ok':True,'name':em.get('name') or '', 'score':float(em.get('match_score') or 0),
       'id':em.get('igdb_id') or '', 'query':em.get('match_query') or '', 'candidates':em.get('candidate_count') or 0,'artwork':_art_keys(art),'reason':'accepted'}
      if repair:
       patch['metadata']=self._merge_external_metadata({**meta,**dict(patch.get('metadata') or {})},em)
       if art:
        merged_art=dict(patch.get('artwork') or {})
        for key,value in art.items():
         if value and key not in merged_art:merged_art[key]=value
        patch['artwork']=merged_art
       if ext.get('steam_appid') and not e.get('store_appid') and not patch.get('store_appid'):patch['store_appid']=int(ext['steam_appid'])
     else:providers['external']={'ok':False,'reason':'no_candidates'}
    except Exception as ex:
     errors.append('external:'+redact_text(ex));providers['external']={'ok':False,'reason':'provider_error','error':redact_text(ex)}
   if repair and patch:
    saved=await asyncio.to_thread(self.catalog.apply_metadata_batch,{catalog_id:patch});out['repair']={'applied':bool(saved.get('ok')),'updated':int(saved.get('updated') or 0),'artwork':_art_keys(patch.get('artwork'))}
    e=await asyncio.to_thread(self.catalog.get,catalog_id) or e;current_art=_art_keys(e.get('artwork'));out['current']['artwork']=current_art;out['current']['has_image']=bool(current_art)
   proposed=sorted({k for p in providers.values() if isinstance(p,dict) for k in (p.get('artwork') or [])})
   accepted=any(isinstance(p,dict) and p.get('reason')=='accepted' for p in providers.values())
   if current_art:
    reason='artwork_ok' if len(current_art)>=2 or 'cover' not in current_art else 'artwork_cover_only'
   elif proposed:reason='artwork_available_not_applied'
   elif errors:reason='provider_error'
   elif accepted:reason='missing_cover'
   else:reason='no_candidates'
   out.update({'providers':providers,'proposed_artwork':proposed,'reason':reason,'errors':errors})
   await asyncio.to_thread(self.logs.add,'info',f"[metadata:diagnostic] id={catalog_id!r} reason={reason} providers={providers!r} repair={bool(repair)}")
   return out
