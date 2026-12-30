"""Detect, repair and recover historical cross-game LinuxRuleZ writes.

Quarantine work is crash-recoverable and observable.  A GameDeck quarantine
never deletes payload bytes: foreign files are renamed into a sibling GameDeck tree,
and an incomplete run is restored automatically on the next backend start.
"""
from __future__ import annotations
import json
import os
import time
from pathlib import Path

from ..core.catalog_common import release_matches_game
from ..core.operation_lock import OperationLock
from ..core.redaction import redact_text
from ..core.safety import is_within, safe_id
from ..core.torrent_launcher import preferred_native_wrapper
from .linuxrulez_layout import linuxrulez_layout_status
from ..core.i18n import tr

_SUCCESS={'installed','done','completed','complete','success'}
_INCOMPLETE='.INCOMPLETE.json'
_EVIDENCE='QUARANTINE.json'


def _resolved(raw):
    try:return Path(str(raw or '')).expanduser().resolve()
    except (OSError,RuntimeError,ValueError):return None


def _runtime_set(app,**patch):
    current=dict(getattr(app,'_linuxrulez_cleanup_runtime',{}) or {})
    current.update(patch)
    current['updated_at']=int(time.time())
    setattr(app,'_linuxrulez_cleanup_runtime',current)
    return current


def linuxrulez_cleanup_runtime(app):
    return dict(getattr(app,'_linuxrulez_cleanup_runtime',{}) or {'phase':'idle','progress':0})


def _job_targets(row):
    out=[]
    for key in ('update_target_dir','extracted_root','install_destination'):
        p=_resolved((row or {}).get(key))
        if p:out.append(p)
    for event in (row or {}).get('install_trace') or []:
        if not isinstance(event,dict):continue
        if str(event.get('stage') or '') not in {'move-plan','move-done','library-commit','complete'}:continue
        for key in ('destination','install_dir'):
            p=_resolved(event.get(key))
            if p:out.append(p)
    return out


def _authoritative_manifest(app, game, catalog_id, root):
    safety=getattr(getattr(app,'torrent_pipeline',None),'update_safety',None)
    if safety is None:return None
    explicit=str((game or {}).get('linuxrulez_layout_manifest') or '')
    if explicit:
        try:
            doc=safety.manifest_info(explicit);meta=doc.get('metadata') if isinstance(doc.get('metadata'),dict) else {}
            if _resolved(doc.get('target'))==root and str(meta.get('catalog_id') or '')==str(catalog_id or '') and str(meta.get('reason') or '')=='legacy-ysi-layout':
                return {'id':explicit,'touched_count':int(doc.get('touched_count') or len(doc.get('touched') or [])),'metadata':meta,'target':doc.get('target')}
        except Exception:pass
    try:rows=safety.list_manifests((game or {}).get('id') or '')
    except Exception:return None
    for row in rows:
        meta=row.get('metadata') if isinstance(row.get('metadata'),dict) else {}
        if _resolved(row.get('target'))!=root:continue
        if str(meta.get('catalog_id') or '')!=str(catalog_id or ''):continue
        if str(meta.get('reason') or '')!='legacy-ysi-layout':continue
        return row
    return None


def _quarantine_base(root,catalog_id):
    root=Path(root);base=root.parent/'GameDeck'/'Quarantine'/safe_id(catalog_id)
    if base==root or is_within(base,root):base=root.parent/'.gamedeck-quarantine'/safe_id(catalog_id)
    return base


def _remove_empty_dirs(root):
    root=Path(root)
    if not root.exists():return
    for d in sorted((p for p in root.rglob('*') if p.is_dir() and not p.is_symlink()),key=lambda p:len(p.parts),reverse=True):
        try:d.rmdir()
        except OSError:pass


def _restore_quarantine(root,qroot):
    root,qroot=Path(root),Path(qroot);restored=[];conflicts=[]
    files=[p for p in qroot.rglob('*') if (p.is_symlink() or p.is_file()) and p.name not in {_INCOMPLETE,_EVIDENCE}]
    for src in files:
        rel=src.relative_to(qroot);dst=root/rel
        if not is_within(dst,root):conflicts.append(rel.as_posix());continue
        if dst.exists() or dst.is_symlink():conflicts.append(rel.as_posix());continue
        try:dst.parent.mkdir(parents=True,exist_ok=True);os.replace(src,dst);restored.append(rel.as_posix())
        except OSError:conflicts.append(rel.as_posix())
    if not conflicts:
        for marker in (qroot/_INCOMPLETE,qroot/_EVIDENCE):
            try:marker.unlink()
            except OSError:pass
        _remove_empty_dirs(qroot)
        try:qroot.rmdir()
        except OSError:pass
    return restored,conflicts


def _recover_for_game(app,game):
    cid=str((game or {}).get('catalog_id') or '')
    root=_resolved((game or {}).get('install_dir'))
    if not cid or not root or not root.is_dir():return {'restored':0,'conflicts':0,'runs':0}
    qbase=_quarantine_base(root,cid)
    if not qbase.is_dir():return {'restored':0,'conflicts':0,'runs':0}
    restored=conflicts=runs=0
    for qroot in sorted((p for p in qbase.iterdir() if p.is_dir()),key=lambda p:p.name):
        if (qroot/_EVIDENCE).is_file():continue
        marker=qroot/_INCOMPLETE
        if marker.is_file():
            try:
                doc=json.loads(marker.read_text(encoding='utf-8'))
                marked=_resolved(doc.get('root'))
                if marked is not None and marked!=root:continue
            except (OSError,ValueError,TypeError):pass
        # An earlier version did not write an in-progress marker. A directory in GameDeck's
        # quarantine tree with no final evidence is therefore treated as interrupted
        # work and restored to the authoritative current install root.
        r,c=_restore_quarantine(root,qroot);restored+=len(r);conflicts+=len(c);runs+=1
        try:app.logs.add('warning',f"linuxrulez-quarantine-recovery · restored={len(r)} conflicts={len(c)} · {qroot} -> {root}")
        except Exception:pass
    return {'restored':restored,'conflicts':conflicts,'runs':runs}


def recover_incomplete_linuxrulez_quarantines(app):
    total={'restored':0,'conflicts':0,'runs':0}
    try:rows=list(app.library.list() or [])
    except Exception:rows=[]
    for game in rows:
        if not isinstance(game,dict):continue
        hint=' '.join(str(game.get(k) or '') for k in ('origin_source','source','provider','release_group')).casefold()
        if 'linuxrulez' not in ''.join(ch for ch in hint if ch.isalnum()):continue
        out=_recover_for_game(app,game)
        for k in total:total[k]+=int(out.get(k) or 0)
    return {'ok':True,**total}


def linuxrulez_contamination_status(app,catalog_id):
    st=linuxrulez_layout_status(app,catalog_id)
    entry=app.catalog.get(catalog_id) or {}
    gid=str(st.get('game_id') or entry.get('installed_game_id') or '')
    game=app.library.get(gid) if gid else None
    root=_resolved(st.get('canonical') or st.get('current') or (game or {}).get('install_dir'))
    runtime=linuxrulez_cleanup_runtime(app)
    if not game or not root or not root.is_dir():
        return {'ok':True,'contaminated':False,'cleanable':False,'game_id':gid,'reason':'installation-unavailable','cleanup':runtime}
    store=getattr(getattr(app,'torrent_pipeline',None),'store',None)
    try:jobs=list(store.load() or []) if store else []
    except Exception:jobs=[]
    cleaned_at=int((game or {}).get('linuxrulez_contamination_cleaned_at') or 0)
    completed_q=_resolved((game or {}).get('linuxrulez_quarantine'))
    cleaned_verified=bool(cleaned_at and completed_q and completed_q.is_dir() and (completed_q/_EVIDENCE).is_file())
    effective_cleaned_at=cleaned_at if cleaned_verified else 0
    bad=[]
    for row in jobs:
        if not isinstance(row,dict) or str(row.get('catalog_id') or '')!=str(catalog_id or ''):continue
        if str(row.get('status') or '').casefold() not in _SUCCESS:continue
        created=int(row.get('created_at') or 0)
        if effective_cleaned_at and created<=effective_cleaned_at:continue
        title=str(row.get('install_name') or row.get('title') or '').strip()
        if not title or release_matches_game(entry,{'title':title}):continue
        targets=_job_targets(row)
        if not any(p==root or is_within(p,root) for p in targets):continue
        bad.append({'job_id':str(row.get('id') or ''),'title':title,'status':str(row.get('status') or ''),'created_at':created,
                    'targets':[str(p) for p in targets if p==root or is_within(p,root)]})
    manifest=_authoritative_manifest(app,game,catalog_id,root)
    return {'ok':True,'contaminated':bool(bad),'cleanable':bool(bad and manifest),'game_id':game.get('id'),'path':str(root),
            'offenders':bad[-8:],'manifest_id':str((manifest or {}).get('id') or ''),'manifest_touched':int((manifest or {}).get('touched_count') or 0),
            'reason':'' if bad else ('already-cleaned' if cleaned_verified else 'no-mismatched-writes'),'cleaned_at':cleaned_at,'cleaned_verified':cleaned_verified,'cleanup':runtime}


def _manifest_files(safety, manifest_id, root):
    doc=safety.manifest_info(manifest_id);target=_resolved(doc.get('target'))
    if target!=root:raise RuntimeError(tr('Le manifeste de référence ne cible pas le dossier actuel', 'The reference manifest does not target the current folder'))
    allowed=set()
    for raw in doc.get('touched') or []:
        rel=Path(str(raw or ''))
        if rel.is_absolute() or '..' in rel.parts or not rel.parts:raise RuntimeError(tr('Chemin invalide dans le manifeste de référence', 'Invalid path in the reference manifest'))
        allowed.add(rel.as_posix())
    if not allowed:raise RuntimeError(tr('Le manifeste de référence est vide', 'The reference manifest is empty'))
    return allowed


def _rollback_quarantine(root,qroot,moved):
    conflicts=[]
    for rel in reversed(moved):
        src=qroot/rel;dst=root/rel
        try:
            if not (src.exists() or src.is_symlink()):continue
            if dst.exists() or dst.is_symlink():conflicts.append(rel.as_posix());continue
            dst.parent.mkdir(parents=True,exist_ok=True);os.replace(src,dst)
        except OSError:conflicts.append(rel.as_posix())
    return conflicts


def clean_linuxrulez_contamination(app,catalog_id):
    initial=linuxrulez_contamination_status(app,catalog_id)
    if not initial.get('contaminated'):return {**initial,'cleaned':False}
    game=app.library.get(initial.get('game_id')) or {};root=_resolved(initial.get('path'))
    if not root or not root.is_dir() or root.is_symlink():return {'ok':False,'error':tr('Dossier LinuxRuleZ invalide', 'Invalid LinuxRuleZ folder')}
    qbase=_quarantine_base(root,catalog_id);qbase.mkdir(parents=True,exist_ok=True)
    lock=OperationLock.try_acquire(qbase/'.cleanup.lock',metadata=f"catalog={safe_id(catalog_id)}")
    if lock is None:
        return {**initial,'ok':False,'busy':True,'cleaned':False,'error':tr('Un nettoyage LinuxRuleZ est déjà en cours', 'A LinuxRuleZ cleanup is already in progress')}
    qroot=None;moved=[];before={k:game.get(k) for k in ('executable','runner','compat_tool','linuxrulez_contamination_cleaned_at','linuxrulez_quarantine')}
    try:
        recovered=_recover_for_game(app,game)
        st=linuxrulez_contamination_status(app,catalog_id)
        if not st.get('contaminated'):
            return {**st,'cleaned':False,'recovered':recovered}
        if not st.get('cleanable'):
            return {**st,'ok':False,'cleaned':False,'error':tr('Contamination détectée, mais aucun manifeste Forza complet de référence n’est disponible : nettoyage automatique refusé', 'Contamination detected, but no complete Forza reference manifest is available: automatic cleanup refused')}
        safety=getattr(getattr(app,'torrent_pipeline',None),'update_safety',None)
        if safety is None:return {'ok':False,'error':tr('Gestionnaire transactionnel indisponible', 'Transaction manager unavailable')}
        try:allowed=_manifest_files(safety,st.get('manifest_id'),root)
        except Exception as exc:return {'ok':False,'error':redact_text(exc)}
        qroot=qbase/f"{int(time.time())}-{safe_id(game.get('id') or 'game')[:24]}"
        qroot.mkdir(parents=True,exist_ok=False)
        (qroot/_INCOMPLETE).write_text(json.dumps({'schema':1,'catalog_id':catalog_id,'game_id':game.get('id'),'root':str(root),'manifest_id':st.get('manifest_id'),'started_at':int(time.time())},ensure_ascii=False),encoding='utf-8')
        _runtime_set(app,catalog_id=catalog_id,game_id=game.get('id'),phase='scanning',progress=1,current=tr('Inventaire du dossier LinuxRuleZ', 'Inventory of the LinuxRuleZ folder'),files_done=0,files_total=0,error='',started_at=int(time.time()))
        try:app.logs.add('warning',f"linuxrulez-contamination-cleanup · start · root={root} manifest={st.get('manifest_id')} offenders={len(st.get('offenders') or [])}")
        except Exception:pass
        files=[p for p in root.rglob('*') if p.is_symlink() or p.is_file()]
        extras=[]
        for index,p in enumerate(files,1):
            rel=p.relative_to(root);key=rel.as_posix()
            if key not in allowed:extras.append((p,rel))
            if index==len(files) or index%500==0:
                _runtime_set(app,phase='scanning',progress=min(30,1+int(index*29/max(1,len(files)))),current=tr(f'Analyse des fichiers · {index}/{len(files)}', f'Scanning the files · {index}/{len(files)}'),files_done=index,files_total=len(files))
        bytes_moved=0
        _runtime_set(app,phase='quarantining',progress=30,current=f'Mise en quarantaine · 0/{len(extras)}',files_done=0,files_total=len(extras))
        for index,(p,rel) in enumerate(extras,1):
            dst=qroot/rel;dst.parent.mkdir(parents=True,exist_ok=True)
            try:bytes_moved+=0 if p.is_symlink() else int(p.stat().st_size)
            except OSError:pass
            os.replace(p,dst);moved.append(rel)
            if index==len(extras) or index%50==0:
                _runtime_set(app,phase='quarantining',progress=30+int(index*55/max(1,len(extras))),current=f'Mise en quarantaine · {index}/{len(extras)}',files_done=index,files_total=len(extras))
                try:app.logs.add('info',f"linuxrulez-contamination-cleanup · progress · {index}/{len(extras)}")
                except Exception:pass
        _remove_empty_dirs(root)
        wrapper=preferred_native_wrapper(root,'start')
        if wrapper is None:raise RuntimeError(tr('Le lanceur LinuxRuleZ attendu est absent après nettoyage', 'The expected LinuxRuleZ launcher is missing after cleanup'))
        adopted=bool(game.get('adopted_shortcut') or game.get('adopted_external') or game.get('launch_backend')=='steam-shortcut')
        fresh=game;_runtime_set(app,phase='finalizing',progress=90,current=tr('Validation du lanceur LinuxRuleZ', 'Checking the LinuxRuleZ launcher'))
        if not adopted:
            merged=app.library.merge(game['id'],{'executable':str(wrapper),'runner':'native','linuxrulez_contamination_cleaned_at':int(time.time()),'linuxrulez_quarantine':str(qroot)})
            if not merged.get('ok'):raise RuntimeError(merged.get('error') or tr('Mise à jour bibliothèque impossible', 'Could not update the library'))
            fresh=merged.get('game') or app.library.get(game['id']) or game
            app.restage(fresh)
        else:
            merged=app.library.merge(game['id'],{'linuxrulez_contamination_cleaned_at':int(time.time()),'linuxrulez_quarantine':str(qroot)})
            if merged.get('ok'):fresh=merged.get('game') or game
        app.catalog.mark_installed(catalog_id,fresh)
        evidence={'schema':1,'catalog_id':catalog_id,'game_id':game.get('id'),'root':str(root),'manifest_id':st.get('manifest_id'),'offenders':st.get('offenders') or [],
                  'moved':[x.as_posix() for x in moved],'bytes_moved':bytes_moved,'created_at':int(time.time())}
        (qroot/_EVIDENCE).write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf-8')
        try:(qroot/_INCOMPLETE).unlink()
        except OSError:pass
        _runtime_set(app,phase='done',progress=100,current=tr(f'Nettoyage terminé · {len(moved)} fichier(s)', f'Cleanup finished · {len(moved)} file(s)'),files_done=len(moved),files_total=len(moved),finished_at=int(time.time()),quarantine=str(qroot))
        try:app.logs.add('warning',f"linuxrulez-contamination-cleanup · done · quarantined={len(moved)} bytes={bytes_moved} · {root} -> {qroot}")
        except Exception:pass
        return {'ok':True,'cleaned':True,'path':str(root),'quarantine':str(qroot),'files_quarantined':len(moved),'bytes_quarantined':bytes_moved,
                'launcher':str(wrapper),'shortcut_preserved':adopted,'game':fresh,'offenders':st.get('offenders') or [],'recovered':recovered}
    except Exception as exc:
        conflicts=_rollback_quarantine(root,qroot,moved) if qroot is not None else []
        try:
            app.library.merge(game['id'],{**before,'linuxrulez_contamination_cleaned_at':before.get('linuxrulez_contamination_cleaned_at') or 0,'linuxrulez_quarantine':before.get('linuxrulez_quarantine') or ''})
            app.catalog.mark_installed(catalog_id,app.library.get(game['id']) or game)
        except Exception:pass
        if qroot is not None and not conflicts:
            try:
                for marker in (qroot/_INCOMPLETE,qroot/_EVIDENCE):
                    try:marker.unlink()
                    except OSError:pass
                _remove_empty_dirs(qroot);qroot.rmdir()
            except OSError:pass
        error=redact_text(exc)
        _runtime_set(app,phase='error',progress=0,current='Nettoyage LinuxRuleZ interrompu',error=error,rollback_conflicts=len(conflicts),finished_at=int(time.time()))
        try:app.logs.add('error',f"linuxrulez-contamination-cleanup · failed · moved={len(moved)} rollback_conflicts={len(conflicts)} · {error}")
        except Exception:pass
        return {'ok':False,'cleaned':False,'error':error,'rolled_back':not conflicts,'rollback_conflicts':conflicts}
    finally:
        lock.release()


__all__=['linuxrulez_contamination_status','clean_linuxrulez_contamination','linuxrulez_cleanup_runtime','recover_incomplete_linuxrulez_quarantines']
