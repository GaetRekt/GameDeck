import { useEffect, useState } from 'react';
import type { CatalogGame } from './steamCatalogState';
import { catalogByStoreAppId, catalogCacheState, safeRpcWithin } from './steamCatalogState';

/**
 * Resolve the GameDeck offer of a native Steam store page after render.
 *
 * The app-details patch picks « no GameDeck release » from the frontend cache at render
 * time. Right after boot that cache can still be empty (backend starting, large catalogue
 * being parsed): « Indisponible » was then shown for games that DO have GameDeck releases
 * until the page was reopened. Ask the backend once (SQLite index, cheap) and follow later
 * cache loads; the caller switches to the real offer as soon as one exists.
 */
export function useStoreOfferResolution(appId:number){
  const [found,setFound]=useState<CatalogGame|null>(()=>catalogByStoreAppId(appId));
  const [checking,setChecking]=useState(()=>!catalogByStoreAppId(appId));
  useEffect(()=>{
    let alive=true;
    const fromCache=()=>{const hit=catalogByStoreAppId(appId);if(alive&&hit){setFound(hit);setChecking(false);}return !!hit;};
    void (async()=>{
      if(fromCache())return;
      const row=await safeRpcWithin(8000,'get_catalog_by_store_appid',appId);
      if(alive&&row&&!row.rpc_error&&row.id&&(!row.stale||row.installed)){setFound(row);setChecking(false);return;}
      // During bootstrap an RPC error/empty cache is not proof that no GameDeck release exists.
      if(alive&&catalogCacheState()==='loaded')setChecking(false);
    })();
    const onCatalog=()=>{fromCache();};
    window.addEventListener('gamedeck-catalog-changed',onCatalog);
    return()=>{alive=false;window.removeEventListener('gamedeck-catalog-changed',onCatalog);};
  },[appId]);
  return {found,checking};
}
