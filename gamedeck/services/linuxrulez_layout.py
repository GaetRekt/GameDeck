"""Repair legacy LinuxRuleZ/YSI install roots without touching user Steam shortcut fields.

Old RCs could materialize a YSI payload into a synthetic ``gsh-*`` folder or adopt the
``game/`` subdirectory as the update root. LinuxRuleZ packages own the top-level folder
announced by their YSI header; updates must overlay that root instead.
"""
from __future__ import annotations
import re
import shutil
from pathlib import Path

from ..core.catalog_common import release_matches_game
from ..core.safety import is_within, safe_id
from ..core.torrent_launcher import preferred_native_wrapper
from ..core.redaction import redact_text
from ..core.i18n import tr


def _norm_hint(value):
    return re.sub(r'[^a-z0-9]+', '', str(value or '').casefold())


def _resolved_path(value):
    try:return Path(str(value or '')).expanduser().resolve()
    except (OSError,RuntimeError,ValueError):return None


def _linuxrulez_hint(game, entry):
    values=[]
    for row in (game or {}, entry or {}):
        if isinstance(row,dict):
            values.extend(row.get(k) for k in ('origin_source','source','provider','catalog_provider','catalog_source_id','release_group'))
            for source in row.get('sources') or []:
                if isinstance(source,dict):values.extend(source.get(k) for k in ('name','source','provider','id','release_group'))
                else:values.append(source)
    return 'linuxrulez' in _norm_hint(' '.join(str(x or '') for x in values))


def _latest_ysi_job(app, catalog_id):
    store=getattr(getattr(app,'torrent_pipeline',None),'store',None)
    rows=list(store.load() or []) if store else []
    rows=[x for x in rows if isinstance(x,dict) and str(x.get('catalog_id') or '')==str(catalog_id or '')]
    rows.sort(key=lambda x:(int(x.get('created_at') or 0),str(x.get('id') or '')),reverse=True)
    def is_ysi(row):
        if row.get('install_kind')=='ysi': return True
        analysis=row.get('analysis') if isinstance(row.get('analysis'),dict) else {}
        rec=analysis.get('recommended') if isinstance(analysis.get('recommended'),dict) else {}
        installer=rec.get('installer') if isinstance(rec.get('installer'),dict) else {}
        return installer.get('format')=='ysi'
    return next((x for x in rows if is_ysi(x)),None)


def _latest_ysi_name(app, catalog_id):
    row=_latest_ysi_job(app,catalog_id) or {}
    name=str(row.get('install_name') or '').strip()
    analysis=row.get('analysis') if isinstance(row.get('analysis'),dict) else {}
    rec=analysis.get('recommended') if isinstance(analysis.get('recommended'),dict) else {}
    info=rec.get('installer') if isinstance(rec.get('installer'),dict) else {}
    name=name or str(info.get('name') or '').strip()
    return name if name and Path(name).name==name and name not in {'.','..','.gamedeck-staging'} else ''


def _library_root(installer, path):
    try:actual=Path(path).expanduser().resolve()
    except OSError:return None
    roots=[]
    for raw in installer._allowed_roots():
        try:root=Path(raw).expanduser().resolve()
        except OSError:continue
        if is_within(actual,root):roots.append(root)
    return max(roots,key=lambda p:len(p.parts)) if roots else None


def _same_catalog_rows(app, catalog_id):
    return [dict(x) for x in (app.library.list() or []) if str((x or {}).get('catalog_id') or '')==str(catalog_id or '')]


def _canonical_owner(rows, canonical, exclude_id=''):
    for row in rows:
        if str(row.get('id') or '')==str(exclude_id or ''):continue
        raw=str(row.get('install_dir') or '').strip()
        if not raw:continue
        try:p=Path(raw).expanduser().resolve()
        except OSError:continue
        if p==canonical or is_within(p,canonical):return row
    return None


def linuxrulez_layout_status(app, catalog_id):
    entry=app.catalog.get(catalog_id) or {}
    rows=_same_catalog_rows(app,catalog_id)
    latest=_latest_ysi_job(app,catalog_id) or {};preferred=str(latest.get('installed_game_id') or '')
    game=app.library.get(preferred) if preferred else None
    if game and str(game.get('catalog_id') or '')!=str(catalog_id or ''):game=None
    gid=str(entry.get('installed_game_id') or '')
    if not game:
        candidate=app.library.get(gid) if gid else None
        game=candidate if candidate and str(candidate.get('catalog_id') or '')==str(catalog_id or '') else None
    if not game and rows:game=rows[0]
    if not game:return {'ok':False,'error':tr('Installation du Catalogue introuvable', 'Catalog install not found'),'needs_repair':False}
    if not _linuxrulez_hint(game,entry):return {'ok':True,'linuxrulez':False,'needs_repair':False,'game_id':game.get('id')}
    raw=str(game.get('install_dir') or '').strip()
    if not raw:return {'ok':False,'error':tr('Dossier d’installation inconnu', 'Install folder unknown'),'needs_repair':False,'game_id':game.get('id')}
    try:current=Path(raw).expanduser().resolve()
    except OSError:return {'ok':False,'error':tr('Dossier d’installation invalide', 'Invalid install folder'),'needs_repair':False,'game_id':game.get('id')}
    name=_latest_ysi_name(app,catalog_id)
    if not name:return {'ok':True,'linuxrulez':True,'needs_repair':False,'game_id':game.get('id'),'current':str(current),'reason':'ysi-name-unknown'}
    root=_library_root(app.installer,current)
    if root is None:return {'ok':True,'linuxrulez':True,'needs_repair':False,'game_id':game.get('id'),'current':str(current),'reason':'outside-managed-roots'}
    canonical=(root/name).resolve()
    synthetic=current.name.startswith('gsh-')
    nested=current!=canonical and current.name.casefold()=='game' and current.parent==canonical
    all_rows=[dict(x) for x in (app.library.list() or []) if isinstance(x,dict)]
    owner=_canonical_owner(all_rows,canonical,game.get('id'))
    owner_ok=not owner or str(owner.get('catalog_id') or '')==str(catalog_id or '')
    owner_supported=not owner or (owner_ok and bool(owner.get('adopted_shortcut') or owner.get('adopted_external')))
    needs=bool(current!=canonical and owner_ok and owner_supported and (synthetic or nested or canonical.exists()))
    return {'ok':True,'linuxrulez':True,'needs_repair':needs,'game_id':game.get('id'),'current':str(current),'canonical':str(canonical),
            'payload_name':name,'synthetic':synthetic,'nested':nested,'canonical_exists':canonical.is_dir(),'canonical_owner_id':(owner or {}).get('id') or '',
            'canonical_owner_adopted':bool((owner or {}).get('adopted_shortcut') or (owner or {}).get('adopted_external')),
            'blocked_by_owner':bool(owner and not owner_supported),
            'owner_catalog_id':str((owner or {}).get('catalog_id') or '')}


def _pick_launcher(root, old_exe, source_root=None):
    root=Path(root);old=Path(str(old_exe or ''))
    # LinuxRuleZ wrappers own the runtime setup and must win over a legacy direct EXE.
    wrapper=preferred_native_wrapper(root,'start')
    if wrapper is not None:return wrapper
    if source_root is not None:
        try:
            rel=old.resolve().relative_to(Path(source_root).resolve());cand=root/rel
            if cand.is_file():return cand
        except (OSError,ValueError):pass
    return None


def repair_linuxrulez_layout(app, catalog_id):
    st=linuxrulez_layout_status(app,catalog_id)
    if st.get('blocked_by_owner'):
        return {**st,'ok':False,'repaired':False,'error':tr('Le dossier LinuxRuleZ canonique est déjà associé à une autre installation du Catalogue ; aucune fusion automatique n’est faite', 'The canonical LinuxRuleZ folder is already tied to another Catalog install; no automatic merge is done')}
    if not st.get('ok') or not st.get('needs_repair'):return {**st,'repaired':False}
    entry=app.catalog.get(catalog_id) or {};game=app.library.get(st.get('game_id'))
    if not game:return {'ok':False,'error':tr('Installation cible introuvable', 'Target install not found')}
    src=Path(st['current']);dst=Path(st['canonical'])
    if not src.is_dir() or src.is_symlink():return {'ok':False,'error':tr(f'Dossier source LinuxRuleZ introuvable/invalide : {src}', f'LinuxRuleZ source folder not found/invalid: {src}')}
    root=_library_root(app.installer,src)
    if root is None or not is_within(dst,root):return {'ok':False,'error':tr('Destination LinuxRuleZ hors bibliothèque autorisée', 'LinuxRuleZ destination outside the allowed library')}
    if dst.is_symlink() or (dst.exists() and not dst.is_dir()):return {'ok':False,'error':tr(f'Destination LinuxRuleZ invalide : {dst}', f'Invalid LinuxRuleZ destination: {dst}')}
    if not release_matches_game(entry,{'title':st.get('payload_name') or ''}):return {'ok':False,'error':tr('Le nom YSI ne correspond pas au jeu du catalogue', 'The YSI name does not match the catalogue game')}
    rows=[dict(x) for x in (app.library.list() or []) if isinstance(x,dict)];owner=_canonical_owner(rows,dst,game.get('id'))
    if owner and str(owner.get('catalog_id') or '')!=str(catalog_id):return {'ok':False,'error':tr('Le dossier LinuxRuleZ canonique appartient à un autre jeu', 'The canonical LinuxRuleZ folder belongs to another game')}
    if owner and not (owner.get('adopted_shortcut') or owner.get('adopted_external')):
        return {'ok':False,'error':tr('Le dossier LinuxRuleZ canonique est déjà géré par une autre installation du Catalogue ; aucune fusion automatique n’est faite', 'The canonical LinuxRuleZ folder is already managed by another Catalog install; no automatic merge is done')}
    # Adopted shortcuts may legitimately point at ``<root>/game/start``. Correct only
    # GameDeck's update root; the Steam shortcut target/start-dir are not changed.
    if (game.get('adopted_shortcut') or game.get('adopted_external')) and is_within(src,dst) and not st.get('synthetic'):
        merged=app.library.merge(game['id'],{'install_dir':str(dst)})
        if not merged.get('ok'):return merged
        fresh=merged['game'];app.catalog.mark_installed(catalog_id,fresh)
        try:app.logs.add('info',f"linuxrulez-layout-repair · adopted-root · {src} -> {dst} · shortcut preserved")
        except Exception:pass
        return {'ok':True,'repaired':True,'method':'adopted-root','old_path':str(src),'path':str(dst),'game':fresh,'shortcut_preserved':True}
    if game.get('adopted_shortcut') or game.get('adopted_external'):
        return {'ok':False,'error':tr('Installation adoptée : le dossier source n’est pas un sous-dossier LinuxRuleZ reconnu', 'Adopted install: the source folder is not a recognised LinuxRuleZ subfolder')}
    safety=getattr(getattr(app,'torrent_pipeline',None),'update_safety',None)
    if safety is None:return {'ok':False,'error':tr('Gestionnaire transactionnel indisponible', 'Transaction manager unavailable')}
    target_game=owner if owner and (owner.get('adopted_shortcut') or owner.get('adopted_external')) else None
    key=safe_id(game.get('id') or catalog_id)
    # The filesystem transaction is the irreversible commit boundary. ``move_source``
    # avoids requiring a second full-game copy; apply_overlay itself restores the source
    # if anything fails before commit. We deliberately do not keep an update snapshot:
    # snapshots treat staging as disposable and a later rollback would remove the moved
    # payload instead of recreating the legacy gsh-* tree.
    try:
        dst.mkdir(parents=True,exist_ok=True)
        overlay=safety.apply_overlay(src,dst,f'linuxrulez-layout-{key}',{'game_id':game.get('id'),'catalog_id':catalog_id,'reason':'legacy-ysi-layout'},False,key,move_source=True)
        manifest_id=str((overlay or {}).get('manifest_id') or '')
    except Exception as exc:
        return {'ok':False,'error':redact_text(exc),'rolled_back':True}
    try:
        if target_game:
            patch={'install_dir':str(dst),'version':game.get('version') or target_game.get('version'),'catalog_provider':game.get('catalog_provider') or target_game.get('catalog_provider'),'catalog_source_id':game.get('catalog_source_id') or target_game.get('catalog_source_id'),'linuxrulez_layout_manifest':manifest_id,'linuxrulez_layout_repaired_at':__import__('time').time_ns()//1_000_000_000,'linuxrulez_layout_old_path':str(src)}
            # Preserve the user's exact adopted executable/Steam identity; only the
            # filesystem root and release metadata become canonical.
            merged=app.library.merge(target_game['id'],patch)
            if not merged.get('ok'):raise RuntimeError(merged.get('error') or tr('Fusion bibliothèque adoptée impossible', 'Could not merge the adopted library entry'))
            fresh=merged['game'];app.library.remove(game['id']);app.steam.unstage(game)
        else:
            launcher=_pick_launcher(dst,game.get('executable'),src)
            patch={'install_dir':str(dst),'linuxrulez_layout_manifest':manifest_id,'linuxrulez_layout_repaired_at':__import__('time').time_ns()//1_000_000_000,'linuxrulez_layout_old_path':str(src)}
            if launcher is not None:patch.update(executable=str(launcher),runner='native' if launcher.suffix.lower()!='.exe' else game.get('runner') or 'proton')
            merged=app.library.merge(game['id'],patch)
            if not merged.get('ok'):raise RuntimeError(merged.get('error') or tr('Mise à jour bibliothèque impossible', 'Could not update the library'))
            fresh=merged['game'];app.restage(fresh)
        app.catalog.mark_installed(catalog_id,fresh)
    except Exception as exc:
        # The files are already safe in the canonical LinuxRuleZ directory. Never try
        # to roll that committed move back by deleting the payload; keep both library
        # records when possible and make the recovery requirement explicit.
        try:app.logs.add('error',f"linuxrulez-layout-repair · metadata-commit-failed · {src} -> {dst} · {redact_text(exc)}")
        except Exception:pass
        return {'ok':False,'error':redact_text(exc),'path':str(dst),'files_migrated':True,'recovery_required':True}
    try:
        if src.exists():shutil.rmtree(src)
    except OSError as exc:
        try:app.logs.add('warning',f"linuxrulez-layout-repair · source-cleanup-failed · {src} · {redact_text(exc)}")
        except Exception:pass
        return {'ok':False,'repaired':False,'files_migrated':True,'recovery_required':True,'error':tr(f'Les fichiers ont été fusionnés mais l’ancien dossier n’a pas pu être supprimé : {redact_text(exc)}', f'The files were merged but the old folder could not be deleted: {redact_text(exc)}'),'old_path':str(src),'path':str(dst),'manifest_id':manifest_id}
    launcher=_pick_launcher(dst,fresh.get('executable'),dst) if isinstance(fresh,dict) else None
    if launcher is None or not launcher.is_file():
        return {'ok':False,'repaired':False,'files_migrated':True,'recovery_required':True,'error':tr('Le dossier a été migré mais aucun lanceur LinuxRuleZ valide n’est présent dans la destination', 'The folder was moved but no valid LinuxRuleZ launcher is in the destination'),'old_path':str(src),'path':str(dst),'manifest_id':manifest_id}
    current=app.library.get(fresh.get('id')) if isinstance(fresh,dict) and fresh.get('id') else fresh
    if not current or _resolved_path(current.get('install_dir'))!=dst:
        return {'ok':False,'repaired':False,'files_migrated':True,'recovery_required':True,'error':tr('Le dossier a été migré mais la bibliothèque du Catalogue ne pointe pas vers la destination canonique', 'The folder was moved but the Catalog library does not point to the canonical destination'),'old_path':str(src),'path':str(dst),'manifest_id':manifest_id}
    try:app.logs.add('info',f"linuxrulez-layout-repair · migrated · {src} -> {dst} · adopted={bool(target_game)} · manifest={manifest_id or 'none'}")
    except Exception:pass
    return {'ok':True,'repaired':True,'postcheck_ok':True,'method':'merge-to-canonical','old_path':str(src),'path':str(dst),'manifest_id':manifest_id,'game':current,'merged_into_adopted':bool(target_game),'shortcut_preserved':bool(target_game)}



__all__=['linuxrulez_layout_status','repair_linuxrulez_layout']
