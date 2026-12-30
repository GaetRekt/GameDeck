"""Secondary metadata lane used after Steam Store matching."""
from __future__ import annotations
from ..core.i18n import tr


def _apply_external(app,entry,patch,bump,bulk_fast):
    try:
        existing_meta=dict(entry.get('enrichment') or {})
        existing_art={**dict(entry.get('artwork') or {}),**dict(patch.get('artwork') or {})}
        need=(app.external_meta.igdb_configured() or not existing_meta.get('description') or not any(existing_art.get(k) for k in ('cover','header','hero')))
        if not need:return None
        try:ext=app.external_meta.lookup(dict(entry),bulk=bulk_fast)
        except TypeError:ext=app.external_meta.lookup(dict(entry))
        if not ext:return None
        em=dict(ext.get('metadata') or {});ea=dict(ext.get('artwork') or {})
        app.logs.add('info',f"[metadata:{ext.get('source') or 'external'}] id={entry.get('id')!r} title={entry.get('title')!r} matched={em.get('name')!r} score={float(em.get('match_score') or 0):.3f} query={em.get('match_query')!r} artwork={sorted(k for k,v in ea.items() if v)!r}")
        patch['metadata']=app._merge_external_metadata(existing_meta,em)
        matched_title=app._external_title_patch(ext)
        if matched_title:patch['matched_title']=matched_title
        if ea:patch['artwork']={**ea,**dict(patch.get('artwork') or {})}
        if ext.get('steam_appid') and not entry.get('store_appid'):
            aid=int(ext['steam_appid']);patch['store_appid']=aid
            # Once IGDB/PCGW proves the Steam identity, official CDN artwork is free:
            # do not spend several SGDB requests just to obtain the same basic assets.
            patch['artwork']={**app.store_metadata.cdn_artwork(aid),**dict(patch.get('artwork') or {})}
        bump('external');bump('external_igdb' if ext.get('source')=='igdb' else 'external_pcgw')
        return ext
    except Exception as ex:
        app.logs.add('warning',f'infos externes {entry.get("title")}: {ex}')
        return None


def enrich_secondary(app,entry,result,patch,*,sgdb,external_enabled,store_blocked,bump,bulk_fast=True,force_refresh=False):
    """Apply low-priority fallbacks to ``patch`` in place.

    Massive scans try IGDB/PCGW first because one paced lookup can provide identity,
    metadata and artwork at once. SteamGridDB is then reserved for rows still missing a
    useful image. The interactive one-game repair path can keep the richer SGDB search.
    """
    if external_enabled and not app._metadata_cancel.is_set() and not result.get('matched'):
        _apply_external(app,entry,patch,bump,bulk_fast)

    combined={**dict(entry.get('artwork') or {}),**dict(patch.get('artwork') or {})}
    need_sgdb=sgdb and not result.get('matched') and (force_refresh or not any(combined.get(k) for k in ('cover','header','hero')))
    if need_sgdb:
        try:
            if store_blocked:app._metadata_job['current']=tr(f"Steam limité · SteamGridDB · {entry.get('title') or entry.get('id')}", f"Steam rate-limited · SteamGridDB · {entry.get('title') or entry.get('id')}")
            try:sg=app.steamgriddb.resolve(dict(entry),min_score=.90,bulk_fast=bulk_fast)
            except TypeError:
                try:sg=app.steamgriddb.resolve(dict(entry),min_score=.90)
                except TypeError:sg=app.steamgriddb.resolve(dict(entry))
            if sg.get('ok'):
                score=float(sg.get('score') or 0);art=sg.get('artwork') or {}
                app.logs.add('info',f"[metadata:steamgriddb] id={entry.get('id')!r} title={entry.get('title')!r} matched={sg.get('name')!r} score={score:.3f} queries={sg.get('query_titles') or []!r} artwork={sorted(k for k,v in art.items() if v)!r}")
                if art:patch['artwork']={**dict(patch.get('artwork') or {}),**art};bump('artwork')
                if score>=.94 and not sg.get('base_fallback'):
                    patch['matched_title']={'title':sg.get('name'),'origin':'steamgriddb','score':score,'min_score':.94}
                    if sg.get('game_id') not in (None,''):patch['sgdb_game_id']=sg.get('game_id')
                    bump('sgdb_only')
        except Exception as ex:app.logs.add('warning',f'SteamGridDB {entry.get("title")}: {ex}')
    return patch
