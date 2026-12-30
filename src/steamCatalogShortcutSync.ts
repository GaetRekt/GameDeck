import type { CatalogGame } from './steamCatalogState';
import {
  GD_LAUNCHER_MARKER,
  isNonSteamShortcutAppId,
  normalizeSteamPath, quoteSteamExe,
  safeRpc,
  shortcutInfo,
} from './steamCatalogState';
import { applyArtwork } from './steamCatalogArtwork';
import { requestArtworkFitPass } from './core/artworkFitPass'; import { keepAdoptedShortcut } from './core/adoptedShortcut';
import { exactExternalShortcutMatch, type ExternalShortcutHit } from './steamCatalogIdentity';
import { sanitizeFrontendError } from './core/frontendError';
import { addCatalogShortcut, applyDirectShortcutRecipe, isFastBulkPlaceholder } from './steamCatalogShortcutCreate';
import { registerInstalledSync } from './core/requestedInstallDriver';
import { tr } from './core/i18n'; import { removeOwnedShortcut } from './core/ownedShortcutRemoval'; import { ownedInSteamLibrary } from './core/steamOwnership';

export async function syncCatalogShortcut(g: CatalogGame, artwork = true, repairArtwork = false, externalIndex?:Map<string,ExternalShortcutHit>, deferCatalogPersist = false, payloadOverride?:any, allowCreate = true) {
  if(g?.steam_native_link)return {ok:true,skipped:true,native_store:true,store_appid:Number(g.store_appid||g.steam_appid||0),catalog_changed:false};
  // A disappeared, uninstalled catalogue row is historical state, not a second game to
  // recreate in Steam. Installed/adopted rows stay eligible so existing user games are
  // never hidden merely because their remote source disappeared.
  if (g?.stale && !g?.installed && !g?.adopted_shortcut)
    return { ok: true, skipped: true, stale: true, catalog_changed: false };
  // Broken Hydra rows with neither a usable title nor magnet dn= get a stable
  // fingerprint-backed placeholder. Keep them visible for diagnostics/manual repair,
  // but never auto-create a misleading Steam shortcut for them.
  if (g?.identity_unreliable && !g?.installed && !g?.adopted_shortcut)
    return { ok: true, skipped: true, unreliable_identity: true, catalog_changed: false };
  // Keep catalogue notifications precise: changing only Steam-side name/artwork does
  // not mutate catalog.json. Creating/replacing a shortcut AppID does.
  let catalogChanged = false;
  const result = (value: any) => ({ ...value, catalog_changed: catalogChanged });
  const apps = (window as any).SteamClient?.Apps;
  if (!apps?.AddShortcut) return result({ ok: false, error: tr('SteamClient.Apps indisponible','SteamClient.Apps unavailable') });
  if(!allowCreate && !Number(g?.steam_appid||0))return result({ok:true,skipped:true,missing_shortcut:true});
  if (g?.light) {
    const full = await safeRpc('get_catalog_entry', g.id);
    if (full && !full.rpc_error && full.id) g = full;
  }
  const p = payloadOverride?.ok ? payloadOverride : await safeRpc('get_catalog_shortcut_payload',g.id);
  if (!p?.ok) return result(p);
  let appId = Number(g.steam_appid || p.steam_appid || 0);
  let createdShortcut = false, pendingMapping:any=null;
  const store = (window as any).appStore;
  // an adopted game is the player's own shortcut, never a second tile nor its link moved (core/adoptedShortcut)
  if (g.adopted_shortcut) { const kept = await keepAdoptedShortcut(g, appId, store, safeRpc); if (kept.done) return result(kept.done); if (kept.app_id !== appId) { catalogChanged = true; appId = kept.app_id; } }
  if (appId && store?.GetAppOverviewByAppID && !g.adopted_shortcut) {   // an adopted one was found above (hidden ones too)
    try {
      if (!store.GetAppOverviewByAppID(appId)) {
        if(!allowCreate)return result({ok:true,skipped:true,shortcut_unavailable:true,app_id:appId});
        const cleared = await safeRpc('clear_catalog_steam_appid',g.id);
        if (cleared?.ok && !cleared?.rpc_error) catalogChanged = true;
        appId = 0;
      }
    } catch {}
  }
  // If Steam already owns/knows the canonical native AppID, its official page is the
  // one true card.  Do not create a second non-Steam GameDeck placeholder for the same
  // game.  Old placeholders are removed only after proving they launch GameDeck.
  const storeId=Number(g.store_appid||0)>>>0;
  let nativeOverview:any=null;
  if(storeId>0 && storeId<0x80000000 && !g.installed && !g.adopted_shortcut){
    try{nativeOverview=store?.GetAppOverviewByAppID?.(storeId) || store?.m_mapApps?.get?.(storeId) || store?.m_mapApps?.get?.(storeId|0) || null;}catch{}
    const owned=!!nativeOverview&&ownedInSteamLibrary(storeId,store);   // known to Steam but not owned: an existing shortcut stays, kept up to date
    if(nativeOverview&&(owned||!appId)){
      if(owned && appId && appId>=0x80000000 && apps?.RemoveShortcut){
        try{
          const own=await shortcutInfo(appId,true);const exe=normalizeSteamPath(own?.executable);
          if(exe && (exe.includes(GD_LAUNCHER_MARKER)||exe.includes('/gamedeck/launchers/'))){
            await removeOwnedShortcut(apps,appId);
            const cleared=await safeRpc('clear_catalog_steam_appid',g.id);
            if(cleared?.ok&&!cleared?.rpc_error)catalogChanged=true;
          }
        }catch(e){console.warn('[GameDeck] native Steam duplicate cleanup',appId,sanitizeFrontendError(e));}
      }
      return result({ok:true,skipped:true,native_store:true,store_appid:storeId});
    }
  }
  // If catalog mode already created a GameDeck placeholder and an exact unmanaged
  // UnifyDeck/user shortcut exists too, keep the external shortcut and remove only the
  // provably GameDeck-owned duplicate. This repairs existing duplicate pairs from older
  // RCs as well as preventing new ones. Installed/adopted games are never auto-removed.
  const external=exactExternalShortcutMatch(g,externalIndex);
  if(appId && external && external.app_id!==appId && !g.installed && !g.adopted_shortcut && apps?.RemoveShortcut){
    try{
      const own=await shortcutInfo(appId,true);const exe=normalizeSteamPath(own?.executable);
      if(exe && (exe.includes(GD_LAUNCHER_MARKER) || exe.includes('/gamedeck/launchers/'))){
        await removeOwnedShortcut(apps,appId);
        const cleared=await safeRpc('clear_catalog_steam_appid',g.id);
        if(cleared?.ok && !cleared?.rpc_error)catalogChanged=true;
        return result({ok:true,skipped:true,external_match:true,external_app_id:external.app_id,external_title:external.title,removed_gamedeck_duplicate:true});
      }
    }catch(e){console.warn('[GameDeck] external duplicate cleanup',appId,sanitizeFrontendError(e));}
  }
  if (!appId) {
    if(!allowCreate)return result({ok:true,skipped:true,missing_shortcut:true});
    if(external){
      return result({ ok: true, skipped: true, external_match: true, external_app_id: external.app_id, external_title: external.title });
    }
    const created=await addCatalogShortcut(apps,g,p,deferCatalogPersist);
    appId=created.appId;
    if(!created.ok)return result({ok:false,error:created.error});
    if(deferCatalogPersist){pendingMapping={catalog_id:g.id,steam_appid:appId};catalogChanged=true;}
    else {
      const saved=await safeRpc('set_catalog_steam_appid',g.id,appId);
      if(saved?.ok===false || saved?.rpc_error)return result({ok:false,error:saved?.error||tr('Impossible de mémoriser le raccourci Steam','Could not record the Steam shortcut'),app_id:appId});
      catalogChanged = true;
    }
    createdShortcut = true;
  }
  const fastCreatedPlaceholder=createdShortcut&&isFastBulkPlaceholder(g,p,deferCatalogPersist);
  try {
    // Adopted non-Steam shortcuts keep the user's exact identity and launch configuration.
    // A freshly-created bulk placeholder already received name/exe/start-dir atomically
    // through AddShortcut; touching it again would reintroduce the registration wait.
    if (!g.adopted_shortcut) {
      if(!fastCreatedPlaceholder){
        apps.SetShortcutName?.(appId, p.title);apps.SetShortcutExe?.(appId, quoteSteamExe(p.launcher));
        apps.SetShortcutStartDir?.(appId, p.start_dir || '');
        const recipe=await applyDirectShortcutRecipe(apps,appId,p);
        if(recipe?.ok===false)return result({ok:false,app_id:appId,retryable:true,error:recipe.error});
        if (p.icon) apps.SetShortcutIcon?.(appId, p.icon);
      }
    }
  } catch (e: any) {
    return result({ ok: false, error: sanitizeFrontendError(e), app_id: appId });
  }
  if (!g.adopted_shortcut) {
    if(!fastCreatedPlaceholder){
      const confirmed=await shortcutInfo(appId,true,(info:any)=>normalizeSteamPath(info.executable)===normalizeSteamPath(p.launcher)&&normalizeSteamPath(info.start_dir)===normalizeSteamPath(p.start_dir||'')&&(!p?.direct_shortcut||String(info.launch_options||'').replace(/\s+/g,' ').trim()===String(p.launch_options||'').replace(/\s+/g,' ').trim()));
      const exeOk=normalizeSteamPath(confirmed.executable)===normalizeSteamPath(p.launcher);
      const dirOk=normalizeSteamPath(confirmed.start_dir)===normalizeSteamPath(p.start_dir||'');
      const optOk=!p?.direct_shortcut || String(confirmed.launch_options||'').replace(/\s+/g,' ').trim()===String(p.launch_options||'').replace(/\s+/g,' ').trim();
      if(!exeOk || !dirOk || !optOk)return result({ok:false,app_id:appId,retryable:true,error:tr(`Steam n’a pas confirmé le raccourci (programme ${exeOk?'confirmé':'non confirmé'}, dossier ${dirOk?'confirmé':'non confirmé'}, options ${optOk?'confirmées':'non confirmées'}). Recharger Steam et le Catalogue puis resynchroniser.`,`Steam did not confirm the shortcut (program ${exeOk?'confirmed':'not confirmed'}, folder ${dirOk?'confirmed':'not confirmed'}, options ${optOk?'confirmed':'not confirmed'}). Reload Steam and the Catalog, then sync again.`)});
    }
  }
  // Parser migrations may absorb old catalogue aliases that previously received their
  // own GameDeck shortcut. Remove only shortcuts we can prove are non-Steam + GameDeck-
  // owned; adopted/user shortcuts are never touched. The call is optional because Steam
  // builds that do not expose RemoveShortcut still remain safe (the old item is simply
  // no longer recreated by GameDeck).
  if (!g.adopted_shortcut && Array.isArray(g.retired_steam_appids) && apps?.RemoveShortcut) {
    for (const raw of g.retired_steam_appids) {
      const retiredId=Number(raw||0);
      if(!retiredId || retiredId===appId || !isNonSteamShortcutAppId(retiredId))continue;
      try {
        const old=await shortcutInfo(retiredId,true);
        const exe=normalizeSteamPath(old?.executable);
        if(exe && (exe.includes(GD_LAUNCHER_MARKER) || exe.includes('/gamedeck/launchers/')))
          await removeOwnedShortcut(apps,retiredId);
      } catch (e) { console.warn('[GameDeck] retired duplicate shortcut', retiredId, sanitizeFrontendError(e)); }
    }
  }
  // Normal catalogue passes stay fast: SetCustomArtwork + cache-miss notification
  // is enough for new/ordinary updates.  The slower clear/wait replacement path is
  // reserved for an explicit one-game repair, never multiplied by 7k shortcuts.
  if (artwork) await applyArtwork(appId, { ...g, steam_appid: appId }, repairArtwork && !createdShortcut);
  return result({ ok: true, app_id: appId, pending_catalog_mapping: pendingMapping, created: createdShortcut });
}

// A game installed in the background gets its Steam entry at once, as when a screen confirmed the installation.
registerInstalledSync(async (catalogId, gameId) => {
  if (!catalogId) {   // A game installed from a local file, outside the catalogue: its own shortcut
    const game = gameId ? await safeRpc('get_game', gameId) : null;
    if (game?.id && !game.rpc_error) await (await import('./core/steamShortcut')).syncSteamShortcut(game);
    return;
  }
  const fresh = await safeRpc('get_catalog_entry', catalogId);
  if (fresh?.id && fresh.installed && !fresh.rpc_error) { await syncCatalogShortcut(fresh, true); requestArtworkFitPass(); }
});
