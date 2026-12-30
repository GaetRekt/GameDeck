import type { CatalogGame } from './steamCatalogState';
import {
  GD_LAUNCHER_MARKER,
  normalizeSteamPath,
  refreshCatalogCache,
  patchCatalogSteamAppId,
  safeRpc,
  shortcutInfo,
  steamShortcutLooksGameDeck,
} from './steamCatalogState';
import { buildExternalShortcutTitleIndex } from './steamCatalogIdentity';
import { syncCatalogShortcut } from './steamCatalogShortcutSync';
import { persistSteamMappings, deferSteamArtwork } from './steamCatalogSyncFast';
import { sanitizeFrontendError } from './core/frontendError'; import { removeOwnedShortcut } from './core/ownedShortcutRemoval';

export { syncCatalogShortcut } from './steamCatalogShortcutSync';
export { syncCollections, removeGameDeckCollections } from './steamCatalogCollections';

export async function syncCatalogToSteam(
  rows: CatalogGame[],
  artwork = true,
  onProgress?: (n: number, total: number) => void,
  repairArtwork = false,
  forceDeferArtwork = false,
  allowCreate = true,
  refreshAfter = true,
) {
  let ok = 0,
    fail = 0,
    cleaned = 0,
    catalogChanged = false;
  let pendingMappings:any[]=[], payloadBatch:Record<string,any>={}, createdSincePause=0;
  // Older RCs left the Steam shortcut behind when a manifest identity disappeared or
  // became unreliable. Those stale GameDeck-owned tiles are a major source of the
  // duplicate blue cards seen in the video. Remove only shortcuts whose loaded Steam
  // details prove they launch GameDeck; never touch installed/adopted/user shortcuts.
  const apps=(window as any).SteamClient?.Apps;
  if(apps?.RemoveShortcut){
    for(const g of rows.filter((x)=>(x?.stale || x?.identity_unreliable) && !x?.installed && !x?.adopted_shortcut && Number(x?.steam_appid||0)>0)){
      const appId=Number(g.steam_appid||0);
      if(!appId)continue;
      let own=steamShortcutLooksGameDeck(appId);
      if(own===null){
        try{const d=await shortcutInfo(appId,true);const exe=normalizeSteamPath(d?.executable);own=!!exe && (exe.includes(GD_LAUNCHER_MARKER)||exe.includes('/gamedeck/launchers/'));}catch{own=false;}
      }
      if(own!==true)continue;
      try{
        await removeOwnedShortcut(apps,appId);
        const cleared=await safeRpc('clear_catalog_steam_appid',g.id);
        if(cleared?.ok && !cleared?.rpc_error){catalogChanged=true;cleaned++;}
      }catch(e){console.warn('[GameDeck] stale shortcut cleanup',appId,sanitizeFrontendError(e));}
    }
  }
  const eligible = rows.filter((g) => (!g?.stale || !!g?.installed || !!g?.adopted_shortcut) && (!g?.identity_unreliable || !!g?.installed || !!g?.adopted_shortcut));
  // Build the UnifyDeck/user-shortcut exact-title index once per bulk pass. Re-scanning
  // Steam's complete m_mapApps for every one of 7k catalogue rows would turn duplicate
  // protection itself into an O(N²) performance regression.
  const externalIndex=buildExternalShortcutTitleIndex();
  // A 7k-entry Hydra catalogue used to call React setState once per row through
  // onProgress, making the progress label itself a renderer hot path. Keep the UI
  // responsive with at most ~200 progress updates and yield between small batches.
  const progressStep = Math.max(1, Math.ceil(eligible.length / 200));
  const resolvedAppIds=new Map<string,number>();
  const deferArtwork=artwork && (forceDeferArtwork || (!repairArtwork && eligible.length>200));
  for (let i = 0; i < eligible.length; i++) {
    if((i&63)===0){
      const ids=eligible.slice(i,i+64).map((x:any)=>String(x.id));
      const batch=await safeRpc('get_catalog_shortcut_payloads',ids);
      payloadBatch=batch?.ok&&!batch?.rpc_error?(batch.payloads||{}):{};
    }
    let r: any = null;
    try {
      // One malformed/temporarily unavailable Steam shortcut must not abort the
      // whole catalogue pass and leave the QAM progress indicator stuck.
      r = await syncCatalogShortcut(eligible[i], deferArtwork?false:artwork, repairArtwork, externalIndex, true, payloadBatch[String(eligible[i].id)], allowCreate);
    } catch (e) {
      const safe=sanitizeFrontendError((e as any)?.message || e || 'unknown error');
      console.warn('[GameDeck] shortcut sync failed', eligible[i]?.id, safe);
      r = { ok: false, error: safe };
    }
    r?.ok ? ok++ : fail++;
    if(r?.ok && Number(r?.app_id||eligible[i]?.steam_appid||0)>0)resolvedAppIds.set(String(eligible[i].id),Number(r?.app_id||eligible[i]?.steam_appid||0));
    catalogChanged = catalogChanged || Boolean(r?.catalog_changed);
    const mapping=r?.pending_catalog_mapping;
    if(mapping?.catalog_id && Number(mapping?.steam_appid||0)){
      pendingMappings.push(mapping);
      // Update the hot frontend map now: newly-created shortcuts immediately get the
      // Installer/Gérer semantics instead of showing Steam's generic Jouer until the
      // entire 15k-row pass finishes.
      patchCatalogSteamAppId(String(mapping.catalog_id),Number(mapping.steam_appid));
      if(pendingMappings.length>=64 && !await persistSteamMappings(pendingMappings.splice(0)))fail++;
    }
    const done=i+1;
    if (onProgress && (done===eligible.length || done===1 || done%progressStep===0)) onProgress(done, eligible.length);
    if ((done & 15) === 0) await new Promise<void>((resolve)=>setTimeout(resolve,0));
    // Steam Big Picture is fragile when thousands of AddShortcut mutations arrive in a burst.
    // Pace actual shortcut creations and yield regularly even for already-known rows.
    if(r?.created){createdSincePause++;await new Promise<void>((resolve)=>setTimeout(resolve,45));}
    if(createdSincePause>=24){createdSincePause=0;await new Promise<void>((resolve)=>setTimeout(resolve,350));}
    else if(eligible.length>1000 && done%128===0)await new Promise<void>((resolve)=>setTimeout(resolve,750));
    else if ((done & 7) === 0) await new Promise<void>((resolve)=>setTimeout(resolve,8));
  }
  if(pendingMappings.length && !await persistSteamMappings(pendingMappings.splice(0)))fail++;
  const artworkDeferred=deferArtwork?deferSteamArtwork(eligible,resolvedAppIds):0;
  // Steam-only metadata/artwork changes do not require a catalogue RPC or a UI
  // invalidation. Refresh only when shortcut creation/replacement changed catalog.json.
  if (catalogChanged && refreshAfter) await refreshCatalogCache();
  return { ok: fail === 0, synced: ok, failed: fail, cleaned, catalog_changed: catalogChanged, artwork_deferred: artworkDeferred };
}
