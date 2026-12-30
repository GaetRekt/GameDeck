import type { CatalogGame } from './steamCatalogState';
import {
  GD_LAUNCHER_MARKER,
  normalizeSteamPath,
  refreshCatalogCache,
  safeRpcWithin,
  shortcutInfo,
  steamShortcutLooksGameDeck,
} from './steamCatalogState';
import { gameRunning } from './core/gameActivity';
import { uiRecentlyActive } from './core/uiActivity';
import { bulk } from './steamCatalogUpkeepOpen';
import { tr } from './core/i18n'; import { removeOwnedShortcut } from './core/ownedShortcutRemoval';

const sleep=(ms:number)=>new Promise<void>((resolve)=>setTimeout(resolve,ms));
function eligible(g:any){return (!g?.stale||!!g?.installed||!!g?.adopted_shortcut)&&(!g?.identity_unreliable||!!g?.installed||!!g?.adopted_shortcut)&&!g?.steam_native_link;}


/** Shortcuts removed between two records of it. Recording rewrites the whole catalogue file and rebuilds the Store's
 * index: on a console, 156 MB at every batch of 16 for a library of 13 505 placeholders —
 * some 130 GB written, and a Store that answered « index en cours de construction » for hours. */
export const CLEANUP_RECORD_EVERY=400;
/** Steam's interface keeps memory at every change of its list of games — it rebuilds its collections and the former
 * ones stay — and dies when its heap is full (2 GB): three crashes on a console, each during
 * this cleanup. Measured there with a forced collection before each reading: 1 to 1.5 MB kept per shortcut when a
 * removal follows each proof of ownership (0.75 s apart), 0.2 MB when removals follow one another. So a batch is proven
 * first and removed in one go, and the cleanup stops by itself, saying so, before the heap is two thirds full. */
export const CLEANUP_HEAP_SHARE=0.6;
export function interfaceHeapShare(){
  try{const m=(performance as any).memory;return m&&m.jsHeapSizeLimit>0?Number(m.usedJSHeapSize)/Number(m.jsHeapSizeLimit):0;}catch{return 0;}
}
const SHORTCUT_TYPE=1073741824;
/** GameDeck's launcher of a catalogue game, and the catalogue identifier it carries — never a community launcher's. */
const ORPHAN_LAUNCHER=/\/gamedeck\/launchers\/catalog-([A-Za-z0-9_.:-]{1,200})\.sh$/;
/** Any launcher of GameDeck's folder: a shortcut whose file is gone launches nothing. */
const ANY_LAUNCHER=/\/gamedeck\/launchers\/([A-Za-z0-9_.-]{1,240}\.sh)$/;
/** Steam lists its non-Steam shortcuts right now: only then is a shortcut it does not list really gone. */
function steamListsShortcuts(){
  try{const map=(window as any).appStore?.m_mapApps;if(!map?.forEach)return false;let found=false;map.forEach((o:any)=>{if(!found&&Number(o?.app_type)===SHORTCUT_TYPE)found=true;});return found;}catch{return false;}
}

export async function cleanupCatalogPlaceholders(rows:CatalogGame[], onProgress?:(n:number,total:number)=>void){
  if(bulk.kind)return {ok:false,busy:true,operation:bulk.kind};
  const targets=(rows||[]).filter((g:any)=>eligible(g)&&!g?.installed&&!g?.installed_game_id&&!g?.adopted_shortcut&&!g?.adopted_external&&Number(g?.steam_appid||0)>=0x80000000);
  const apps=(window as any).SteamClient?.Apps;if(!apps?.RemoveShortcut)return {ok:false,error:tr('SteamClient.Apps.RemoveShortcut indisponible','SteamClient.Apps.RemoveShortcut unavailable')};
  bulk.kind='cleanup';const epoch=++bulk.epoch;let removed=0,cleared=0,skipped=0,done=0,unrecorded=0,orphans=0,pending:string[]=[];
  const listed=steamListsShortcuts();
  // What was removed from Steam is recorded in the catalogue by large groups, and always before this function returns.
  // One record is one rewrite of the catalogue: 17 s for 156 MB on a console, and past the 30 s of an ordinary
  // call when the disk is busy. Measured there: the third record timed out, and the 400 single
  // calls that replaced it each read the whole catalogue again — an hour without a removal. A record is now given three
  // minutes and asked twice (clearing twice clears once); what still cannot be recorded stops the run and is left to
  // the next pass, which clears what Steam no longer lists.
  const record=async()=>{
    const ids=pending;pending=[];if(!ids.length)return true;
    for(let attempt=0;attempt<2;attempt++){
      const r:any=await safeRpcWithin(180000,'clear_catalog_steam_appids_batch',ids);
      if(r&&!r.rpc_error&&typeof r.updated==='number'){cleared+=ids.length-Number(r.missing||0);return true;}
    }
    unrecorded+=ids.length;return false;
  };
  const result=async(extra:any={})=>{
    const recorded=(await record())&&unrecorded===0;
    return {ok:recorded,...extra,processed:done,total:targets.length,removed,cleared,skipped,unrecorded,orphans,...(recorded?{}:{error:tr(`Le catalogue n’a pas pu noter ${unrecorded} retraits ; relancer « Alléger » pour les rattraper`,`The catalog could not record ${unrecorded} removals; run “Lighten” again to catch up`)})};
  };
  try{
    onProgress?.(0,targets.length);
    for(let base=0;base<targets.length;base+=16){
      if(epoch!==bulk.epoch)return await result({cancelled:true});
      if(gameRunning())return await result({paused:true,reason:'game'});
      while(uiRecentlyActive(900)&&epoch===bulk.epoch&&!gameRunning())await sleep(600);
      if(epoch!==bulk.epoch)return await result({cancelled:true});
      if(gameRunning())return await result({paused:true,reason:'game'});
      if(interfaceHeapShare()>CLEANUP_HEAP_SHARE)return await result({paused:true,reason:'memory'});
      // 1. the proof, for the whole batch: nothing is removed yet
      const proven:any[]=[];
      for(const g of targets.slice(base,base+16)){
        if(epoch!==bulk.epoch)break;
        const appId=Number((g as any).steam_appid||0)>>>0;let own=steamShortcutLooksGameDeck(appId);
        const store=(window as any).appStore,present=store?.GetAppOverviewByAppID?.(appId)||store?.m_mapApps?.get?.(appId)||store?.m_mapApps?.get?.(appId|0);
        if(own===null&&present){try{const d=await shortcutInfo(appId,true),exe=normalizeSteamPath(d?.executable);own=!!exe&&(exe.includes(GD_LAUNCHER_MARKER)||exe.includes('/gamedeck/launchers/'));}catch{own=false;}}
        if(own===true)proven.push(g);
        // A shortcut Steam no longer lists: a removal whose record was not written (the plugin was reloaded mid-way).
        else if(own===null&&!present&&listed){pending.push(String((g as any).id));done++;}
        else{skipped++;done++;}
      }
      // 2. the removals, one after the other with nothing in between
      for(const g of proven){
        if(epoch!==bulk.epoch)break;
        const appId=Number((g as any).steam_appid||0)>>>0;
        try{await removeOwnedShortcut(apps,appId);removed++;pending.push(String((g as any).id));}catch{skipped++;}
        done++;
      }
      onProgress?.(done,targets.length);
      if(pending.length>=CLEANUP_RECORD_EVERY&&!(await record()))return await result();
      if(base+16<targets.length)await sleep(850);
    }
    // 3. Shortcuts of GameDeck's catalogue launcher whose game has left the catalogue: the catalogue cannot name them
    // (twelve stayed in the user's library). Steam's own list is read, each launcher asked, and the
    // backend says which games are neither in the catalogue nor installed.
    if(listed&&epoch===bulk.epoch&&!gameRunning()&&interfaceHeapShare()<=CLEANUP_HEAP_SHARE){
      const known=new Set((rows||[]).map((g:any)=>Number(g?.steam_appid||0)>>>0).filter(Boolean)),others:number[]=[];
      try{(window as any).appStore.m_mapApps.forEach((o:any,id:number)=>{const appId=Number(id)>>>0;if(Number(o?.app_type)===SHORTCUT_TYPE&&!known.has(appId))others.push(appId);});}catch{}
      const found:{appId:number;id:string}[]=[],files:{appId:number;name:string}[]=[];
      for(let base=0;base<others.length&&epoch===bulk.epoch;base+=16)
        await Promise.all(others.slice(base,base+16).map(async appId=>{
          try{const d=await shortcutInfo(appId,true),exe=normalizeSteamPath(d?.executable),launcher=ORPHAN_LAUNCHER.exec(exe),file=ANY_LAUNCHER.exec(exe);if(launcher)found.push({appId,id:launcher[1]});else if(file)files.push({appId,name:file[1]});}catch{}
        }));
      if(found.length&&epoch===bulk.epoch){
        const reply:any=await safeRpcWithin(60000,'get_catalog_orphan_ids',found.map(row=>row.id));
        const gone=new Set<string>(reply?.ok&&Array.isArray(reply.ids)?reply.ids.map(String):[]);
        for(const row of found){
          if(epoch!==bulk.epoch)break;
          if(!gone.has(row.id))continue;
          try{await removeOwnedShortcut(apps,row.appId);orphans++;}catch{skipped++;}
        }
      }
      if(files.length&&epoch===bulk.epoch){
        const reply:any=await safeRpcWithin(60000,'get_missing_launchers',files.map(row=>row.name));
        const gone=new Set<string>(reply?.ok&&Array.isArray(reply.names)?reply.names.map(String):[]);
        for(const row of files){if(epoch!==bulk.epoch)break;if(gone.has(row.name))try{await removeOwnedShortcut(apps,row.appId);orphans++;}catch{skipped++;}}
      }
    }
    const said=await result();await refreshCatalogCache();return said;
  } finally { try{await record();}catch{} bulk.kind=''; }
}
