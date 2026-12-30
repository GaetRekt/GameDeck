"""Best-effort, non-destructive runtime self-healing.

This pass repairs derived state only: presence flags, generated launchers and missing
artwork cache files. It never deletes a library record or redownloads game payloads.
"""
import asyncio
import re
from pathlib import Path

from ..core.catalog_reconcile_probe import reconcile_presence
from ..core.redaction import redact_text
from ..core.onlinefix_compat import PREPARE_VERSION
from ..core.onlinefix_steam_identity import compatible_launcher
from ..core.torrent_launcher import preferred_native_wrapper
from ..core.linuxrulez_steam_recipe import apply_linuxrulez_steam_recipe
from ..core.i18n import tr


def _adopted(game):
    game=game or {}
    return bool(game.get('adopted_shortcut') or game.get('adopted_external') or game.get('launch_backend')=='steam-shortcut')


def _derived_state(app,game,entry):
    name=app.steam._name(game)
    launcher=str(game.get('steam_launcher') or '');desktop=str(game.get('steam_desktop') or '')
    expected_launcher=Path(launcher) if launcher else app.steam.launcher_dir / f"{name}.sh"
    expected_desktop=Path(desktop) if desktop else app.steam.desktop_dir / f"gamedeck-{name}.desktop"
    catalog_launcher=None
    if entry and str(entry.get('installed_game_id') or '')==str(game.get('id') or ''):
        catalog_safe=app.steam._safe('catalog-' + str(entry.get('id') or 'catalog'));catalog_launcher=app.steam.launcher_dir / f"{catalog_safe}.sh"
    artifacts_ok=expected_launcher.is_file() and expected_desktop.is_file() and (catalog_launcher is None or catalog_launcher.is_file())
    if artifacts_ok and not _adopted(game):
        # A wrapper written before the stray-board rule is derived state; restage it once.
        from ..core.wrapper_rules import current
        try:artifacts_ok=all(current(t.read_text(encoding='utf-8',errors='replace')) for t in (expected_launcher,catalog_launcher) if t is not None)
        except OSError:artifacts_ok=False
    # Migration: an earlier version could persist an Online-Fix profile while its generated
    # Steam-home launcher still lacked the required DLL environment. Mark that derived
    # launcher stale so the normal non-destructive startup reconcile restages it once.
    profile=game.get('onlinefix_profile') if isinstance(game.get('onlinefix_profile'),dict) else {}
    hint=' '.join(str(game.get(k) or '') for k in ('origin_source','source','catalog_provider','catalog_source_id','release_group')).casefold()
    onlinefix_hint=bool(profile.get('detected')) or 'online-fix' in hint or 'onlinefix' in hint
    if artifacts_ok and onlinefix_hint and not _adopted(game):
        # profiles/wrappers created before the current compatibility policy are
        # derived state. Re-stage them once so existing Online-Fix installs receive the
        # same DLL overrides/AppID environment as newly installed games.
        if int(profile.get('prepare_version') or 0) < PREPARE_VERSION:
            artifacts_ok=False
        elif profile.get('detected') and profile.get('managed'):
            try:
                appid=int(profile.get('steam_appid') or 0)
                for target in (expected_launcher, catalog_launcher):
                    if target is not None and not compatible_launcher(target.read_text(encoding='utf-8',errors='replace'),appid):
                        artifacts_ok=False
            except OSError:
                artifacts_ok=False
    cache=dict(game.get('artwork_cache') or {})
    return artifacts_ok,{k for k,v in cache.items() if v and Path(str(v)).is_file()}


def _repair_linuxrulez_wrapper(app, game, entry=None):
    """Repair LinuxRuleZ launch binding without overriding an explicit package recipe.

    Earlier versions could bind the raw game executable or a generic ``start`` wrapper.  Newer
    LinuxRuleZ payloads may instead ship a README requiring one exact loader to be a
    non-Steam shortcut with Steam launch options.  That safe local recipe has priority;
    the historical wrapper fallback is used only when no recipe is present.
    """
    if _adopted(game): return None
    recipe_game,recipe=apply_linuxrulez_steam_recipe(game,getattr(app,'logs',None))
    if recipe.get('detected'):
        patch={k:recipe_game.get(k) for k in ('executable','runner','steam_shortcut_recipe','steam_direct_shortcut')}
        if any(game.get(k)!=v for k,v in patch.items()):
            history=list(game.get('launcher_recovery_history') or [])[-7:]
            history.append({'executable':str(game.get('executable') or ''),'runner':str(game.get('runner') or ''),
                            'compat_tool':str(game.get('compat_tool') or ''),'changed_at':__import__('time').time_ns()//1_000_000_000,
                            'reason':'linuxrulez-steam-recipe'})
            patch.update({'launcher_recovery_history':history[-8:],'launcher_recovery_last_reason':'linuxrulez-steam-recipe'})
            merged=app.library.merge(game['id'],patch)
            fresh=(merged.get('game') if isinstance(merged,dict) else None) or app.library.get(game['id'])
            try:app.logs.add('info',f"self-heal LinuxRuleZ Steam recipe: {game.get('title') or game.get('id')} -> {Path(recipe['executable']).name}")
            except Exception:pass
            return fresh
        return None
    values=[game.get(k) for k in ('origin_source','source','catalog_provider','catalog_source_id','release_group')]
    if isinstance(entry,dict):
        values.extend(entry.get(k) for k in ('origin_source','source','provider','catalog_provider','catalog_source_id','release_group'))
        for source in entry.get('sources') or []:
            if isinstance(source,dict): values.extend(source.get(k) for k in ('name','source','provider','id','release_group'))
            else: values.append(source)
    hint=' '.join(str(x or '') for x in values).casefold()
    if 'linuxrulez' not in re.sub(r'[^a-z0-9]+','',hint): return None
    root=Path(str(game.get('install_dir') or ''))
    current=Path(str(game.get('executable') or ''))
    if not root.is_dir() or not current.is_file() or current.suffix.casefold()!='.exe': return None
    wrapper=preferred_native_wrapper(root,'start')
    if wrapper is None or str(wrapper)==str(current): return None
    history=list(game.get('launcher_recovery_history') or [])[-7:]
    history.append({'executable':str(current),'runner':str(game.get('runner') or ''),'compat_tool':str(game.get('compat_tool') or ''),'changed_at':__import__('time').time_ns()//1_000_000_000,'reason':'linuxrulez-wrapper-self-heal'})
    merged=app.library.merge(game['id'],{'executable':str(wrapper),'runner':'native','launcher_recovery_history':history[-8:],'launcher_recovery_last_reason':'linuxrulez-wrapper-self-heal'})
    fresh=(merged.get('game') if isinstance(merged,dict) else None) or app.library.get(game['id'])
    try: app.logs.add('info',f"self-heal LinuxRuleZ launcher: {game.get('title') or game.get('id')} -> {wrapper.name}")
    except Exception: pass
    return fresh

def _repair_suspicious_launcher(app, game):
    exe=Path(str(game.get('executable') or ''));root=Path(str(game.get('install_dir') or ''))
    analyzer=getattr(getattr(app,'torrent_pipeline',None),'analyzer',None)
    if not analyzer or not exe or not root.is_dir() or not analyzer.suspicious_launcher(exe):return None
    analysis=analyzer.analyze(root,{})
    best=analysis.get('recommended')
    if not best or not analyzer.confident(analysis) or str(best.get('path') or '')==str(exe):return None
    patch={'executable':str(best['path']),'runner':best.get('runner') or game.get('runner') or 'native'}
    merged=app.library.merge(game['id'],patch)
    return (merged.get('game') if isinstance(merged,dict) else None) or app.library.get(game['id'])


async def reconcile_runtime(app, limit=60, artwork_limit=12, progress_cb=None):
    try:limit=max(1,min(500,int(limit or 60)))
    except (TypeError,ValueError):limit=60
    try:artwork_limit=max(0,min(50,int(artwork_limit or 0)))
    except (TypeError,ValueError):artwork_limit=12
    result={'ok':True,'presence_changed':0,'present':0,'offline':0,'missing':0,'degraded':0,
            'launchers_repaired':0,'launcher_targets_repaired':0,'artwork_repaired':0,'artwork_failed':0,'checked':0}
    def emit(phase,current,progress,done=0,total=0,detail=''):
        if not progress_cb:return
        try:progress_cb(phase=phase,current=current,progress=progress,done=done,total=total,detail=detail,error='')
        except Exception:pass
    emit('presence',tr('Vérification des installations locales', 'Checking the local installs'),3)
    try:
        presence=await asyncio.to_thread(app.library.reconcile_presence)
        for key in ('count','present','offline','missing','degraded','unknown'):
            if key=='count':result['presence_changed']=int(presence.get(key) or 0)
            elif key in result:result[key]=int(presence.get(key) or 0)
    except Exception as exc:
        result['ok']=False;result['presence_error']=redact_text(exc)

    emit('catalog',tr('Réconciliation avec le catalogue', 'Reconciling with the catalogue'),12)
    try:await asyncio.to_thread(reconcile_presence, app.catalog)
    except Exception as exc:
        result['ok']=False;result['catalog_error']=redact_text(exc)

    rows=(await asyncio.to_thread(app.library.list))[:limit]
    art_budget=artwork_limit
    total_rows=len(rows)
    emit('items',tr(f'Inspection locale 0/{total_rows}', f'Local inspection 0/{total_rows}'),20,0,total_rows)
    for row_index,game0 in enumerate(rows,1):
        game=dict(game0 or {});result['checked']+=1
        if total_rows:
            emit('items',tr(f"Inspection locale {row_index}/{total_rows}", f"Local inspection {row_index}/{total_rows}"),20+int(68*row_index/max(1,total_rows)),row_index,total_rows,str(game.get('title') or game.get('id') or '')[:120])
        if str(game.get('installation_state') or '') not in {'present','degraded','delegated','unknown'}:
            continue
        cid=str(game.get('catalog_id') or '')
        entry=await asyncio.to_thread(app.catalog.get,cid) if cid else None

        if game.get('id') and not _adopted(game):
            before=dict(game)
            try:
                repaired=await asyncio.to_thread(_repair_linuxrulez_wrapper,app,game,entry)
                if not repaired:
                    repaired=await asyncio.to_thread(_repair_suspicious_launcher,app,game)
                if repaired:
                    try:
                        game=dict(await asyncio.to_thread(app.restage,repaired) or repaired);result['launcher_targets_repaired']+=1
                    except Exception:
                        await asyncio.to_thread(app.library.merge,game['id'],{k:before.get(k) for k in ('executable','runner','compat_tool','launcher_recovery_history','launcher_recovery_last_reason')})
                        try:await asyncio.to_thread(app.restage,before)
                        except Exception:pass
                        raise
            except Exception as exc:
                result['ok']=False;result.setdefault('launcher_errors',[]).append(redact_text(exc)[:240])

        # Generated shell launchers are cheap and deterministic. Only rewrite when the
        # recorded file is missing so startup does not churn mtime/Steam state.
        if game.get('id') and not _adopted(game):
            artifacts_ok,_=await asyncio.to_thread(_derived_state,app,game,entry)
            if not artifacts_ok:
                try:
                    fixed=await asyncio.to_thread(app.restage,game)
                    game=dict(fixed or await asyncio.to_thread(app.library.get,game.get('id')) or game)
                    result['launchers_repaired']+=1
                except Exception as exc:
                    result['ok']=False;result.setdefault('launcher_errors',[]).append(redact_text(exc)[:240])

        # Repair only already-known artwork URLs; no fuzzy metadata lookup is triggered
        # here. ArtworkManager fetches only missing hashed targets and keeps TLS checks.
        if art_budget>0 and game.get('id'):
            artwork={}
            if isinstance((entry or {}).get('artwork'),dict):artwork.update(entry.get('artwork') or {})
            if isinstance(game.get('artwork'),dict):artwork.update(game.get('artwork') or {})
            cache=dict(game.get('artwork_cache') or {})
            _,cached_files=await asyncio.to_thread(_derived_state,app,game,entry)
            missing={k:v for k,v in artwork.items() if isinstance(v,str) and v.startswith('https://') and k not in cached_files}
            if missing:
                art_budget-=1
                try:
                    fetched=await app.artwork.fetch(game['id'],missing)
                    if fetched:
                        cache.update(fetched)
                        await asyncio.to_thread(app.library.merge,game['id'],{'artwork':artwork,'artwork_cache':cache})
                        result['artwork_repaired']+=len(fetched)
                    result['artwork_failed']+=max(0,len(missing)-len(fetched))
                except Exception as exc:
                    result['artwork_failed']+=len(missing);result['ok']=False
                    result.setdefault('artwork_errors',[]).append(redact_text(exc)[:240])

    # Community wrappers are not library games: the same once-only rewrite, through their own staging.
    try:
        from ..core.community_restage import restage_stale
        result['launchers_repaired']+=await asyncio.to_thread(restage_stale,app)
    except Exception as exc:
        result['ok']=False;result.setdefault('launcher_errors',[]).append(redact_text(exc)[:240])

    try:
        # A source kept as « hydra » whose address serves a GameSourceHub catalogue is read as one, then synchronised
        from ..providers.source_kind import reread_as_manifest
        reread=await asyncio.to_thread(reread_as_manifest,app.providers)
        if reread:
            result['sources_reread']=reread
            await asyncio.to_thread(app.logs.add,'info','sources relues comme catalogue GameSourceHub : '+', '.join(reread))
            for pid in reread:
                started=await asyncio.to_thread(app.start_source_refresh_job,pid)
                # Another catalogue operation runs: it, or the next synchronisation, reads the source as it now is.
                if not (isinstance(started,dict) and started.get('ok')):await asyncio.to_thread(app.logs.add,'info',f'source {pid} : à synchroniser ({redact_text((started or {}).get("error") or "occupé")[:160]})')
    except Exception as exc:
        result.setdefault('source_errors',[]).append(redact_text(exc)[:240])
    try:
        # The small « pas installé » launchers whose Steam shortcut was removed long ago
        from ..core.waiting_launchers import sweep
        result['waiting_launchers_removed']=int((await asyncio.to_thread(sweep,app)).get('removed') or 0)
    except Exception as exc:
        result.setdefault('launcher_errors',[]).append(redact_text(exc)[:240])

    # Re-project any library presence fields changed during this pass.
    emit('finalize',tr('Finalisation des index et états Steam', 'Finalizing the Steam indexes and states'),94,result['checked'],total_rows)
    try:await asyncio.to_thread(reconcile_presence, app.catalog)
    except Exception as exc:
        result['ok']=False;result['catalog_finalize_error']=redact_text(exc)[:240]
    emit('done',tr('Réconciliation terminée', 'Reconciliation finished'),100,result['checked'],total_rows)
    return result
