import type { CatalogGame } from './steamCatalogState';
import {
  GD_LAUNCHER_MARKER, isCommunityLauncherPath,
  cachedShortcutInfo,
  catalogCacheState,
  getCatalogRows,
  normalizeSteamPath,
  safeRpc,
  shortcutInfo,
  steamShortcutLooksGameDeck,
} from './steamCatalogState';
import { normalizeExternalShortcutTitle } from './steamCatalogIdentity';
import { catalogRelinker } from './steamCatalogRelink';
import { tr } from './core/i18n'; import { removeOwnedShortcut } from './core/ownedShortcutRemoval';
export { relinkCatalogShortcuts } from './steamCatalogRelink';
export { cleanupCatalogPlaceholders } from './steamCatalogBulk';

/** Remove shortcuts created by old GameDeck builds that are no longer referenced.
 * Ownership is proven from the launcher executable; current catalogue and library AppIDs
 * are protected. No game directory, adopted shortcut or third-party shortcut is touched.
 * A shortcut whose launcher names a live entry that lost its Steam identifier is linked
 * back to it instead: it is not an orphan. Without a loaded catalogue nothing is removed. */
/** Shortcuts whose program is not GameDeck's (emulators, other launchers…): read once per session, not at every
 * synchronisation — Steam can take up to 1.5 s to hand over the details of each. A shortcut's id comes from its
 * program and name: one of these never becomes GameDeck's. */
const foreignShortcuts=new Set<number>();
export async function cleanupLegacyGameDeckShortcuts(rows?: CatalogGame[]) {
  if(!rows){if(catalogCacheState()!=='loaded')return {ok:false,removed:0,skipped:0,error:tr('Catalogue non chargé','Catalog not loaded')};rows=getCatalogRows();}
  const apps=(window as any).SteamClient?.Apps;
  const map=(window as any).appStore?.m_mapApps;
  if(!apps?.RemoveShortcut || !map?.forEach)return {ok:false,removed:0,skipped:0,error:tr('API Steam shortcuts indisponible','Steam shortcuts API unavailable')};
  const protectedIds=new Set<number>();
  const libraryIds=new Set<number>(),served=new Set<string>();
  const rowBySteamId=new Map<number,CatalogGame>();
  for(const g of (rows||[])){
    const id=Number(g?.steam_appid||0)>>>0;
    if(id>=0x80000000){
      rowBySteamId.set(id,g);
      if(!g?.stale || g?.installed || g?.adopted_shortcut)protectedIds.add(id);
    }
  }
  // Without the library the installed games' own shortcuts are unknown: remove nothing.
  let lib:any=null;try{lib=await safeRpc('get_library');}catch{}
  if(!Array.isArray(lib))return {ok:false,removed:0,skipped:0,error:tr('Bibliothèque indisponible','Library unavailable')};
  for(const g of lib){
    const id=Number(g?.steam_appid||0)>>>0;
    if(id>=0x80000000){protectedIds.add(id);libraryIds.add(id);if(g?.catalog_id)served.add(String(g.catalog_id));}
  }
  const overviews=new Map<number,any>();
  try{map.forEach((overview:any,key:any)=>{
    const id=Number(overview?.appid ?? overview?.app_id ?? key ?? 0)>>>0;
    if(id>=0x80000000)overviews.set(id,overview);
  });}catch{}
  const ownership=new Map<number,boolean>(),launchers=new Map<number,string>(),relink=catalogRelinker(rows,new Set(overviews.keys()),served);
  const isOwned=async(id:number)=>{
    if(ownership.has(id))return ownership.get(id)===true;
    if(foreignShortcuts.has(id)){ownership.set(id,false);return false;}
    let own=steamShortcutLooksGameDeck(id);
    if(own===null){
      try{const d=await shortcutInfo(id,true);const exe=normalizeSteamPath(d?.executable);launchers.set(id,exe);own=!!exe&&!isCommunityLauncherPath(exe)&&(exe.includes(GD_LAUNCHER_MARKER)||exe.includes('/gamedeck/launchers/'));if(exe&&!own)foreignShortcuts.add(id);}catch{own=false;}
    }else{launchers.set(id,cachedShortcutInfo(id).executable);if(own===false)foreignShortcuts.add(id);}
    ownership.set(id,own===true);return own===true;
  };
  let removed=0,skipped=0,exactDuplicateGroups=0,exactDuplicatesRemoved=0;

  // Phase 1 — true orphans: no current catalogue/library reference at all.
  const candidates=[...overviews.keys()].filter(id=>!protectedIds.has(id));
  for(const id of candidates){
    if(!await isOwned(id)){skipped++;continue;}
    const back=relink.claim(id,launchers.get(id));
    if(back){protectedIds.add(id);rowBySteamId.set(id,back);continue;}
    try{await removeOwnedShortcut(apps,id);removed++;overviews.delete(id);}catch{skipped++;}
  }
  const relinked=await relink.save();

  // Phase 2 — very old RCs could leave *two still-referenced* GameDeck shortcuts for
  // one exact title (old numeric/manifest identity + the current canonical identity).
  // Current GameDeck models releases as sources of one game, so two uninstalled owned
  // cards with exactly the same normalized title are never useful.  Keep a library /
  // adopted/installed mapping first; otherwise keep the richest current catalogue row.
  // If two separate installed library entries exist, preserve both as a deliberate
  // side-by-side install.  Third-party shortcuts are never candidates because ownership
  // is re-verified from the executable before removal.
  const byTitle=new Map<string,number[]>();
  for(const [id,overview] of overviews){
    const title=String(overview?.display_name || overview?.sort_as || overview?.name || '');
    const key=normalizeExternalShortcutTitle(title);
    if(!key)continue;
    const ids=byTitle.get(key)||[];ids.push(id);byTitle.set(key,ids);
  }
  for(const ids of byTitle.values()){
    if(ids.length<2)continue;
    const owned:number[]=[];
    for(const id of ids)if(await isOwned(id))owned.push(id);
    if(owned.length<2)continue;
    const hard=owned.filter(id=>libraryIds.has(id) || !!rowBySteamId.get(id)?.installed || !!rowBySteamId.get(id)?.adopted_shortcut);
    if(hard.length>1)continue;
    const rank=(id:number)=>{
      const g=rowBySteamId.get(id) as any;
      return (hard.includes(id)?1000:0)+(g?.stale?0:100)+(Number(g?.store_appid||0)>0?20:0)+Math.min(10,Number(g?.source_count||g?.sources?.length||0));
    };
    const keep=[...owned].sort((a,b)=>rank(b)-rank(a))[0];
    exactDuplicateGroups++;
    for(const id of owned){
      if(id===keep)continue;
      const g=rowBySteamId.get(id) as any;
      try{
        await removeOwnedShortcut(apps,id);removed++;exactDuplicatesRemoved++;
        // Prevent the next delta pass from recreating the duplicate. A live historical
        // row can temporarily share the canonical shortcut until backend identity cleanup
        // absorbs it; a stale row simply loses its obsolete mapping.
        if(g?.id){
          if(!g?.stale)await safeRpc('set_catalog_steam_appid',g.id,keep);
          else await safeRpc('clear_catalog_steam_appid',g.id);
        }
      }catch{skipped++;}
    }
  }
  return {ok:true,removed,skipped,relinked,protected:protectedIds.size,scanned:candidates.length,exact_duplicate_groups:exactDuplicateGroups,exact_duplicates_removed:exactDuplicatesRemoved};
}
