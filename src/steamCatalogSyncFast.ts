import { steamPresentationKinds } from './core/steamArtworkPolicy';
import type { CatalogGame } from './steamCatalogState';
import { safeRpc, safeRpcWithin } from './steamCatalogState';
import { applyArtwork, startSteamArtworkWrites } from './steamCatalogArtwork';
import { sanitizeFrontendError } from './core/frontendError';
import { afterGame } from './core/gameActivity';
import { registerWorker } from './core/backgroundWorkers';
import { registerTelemetrySource } from './core/frontendTelemetry';
import { uiRecentlyActive } from './core/uiActivity';

export async function persistSteamMappings(batch:any[]){
  if(!batch.length)return true;
  const saved=await safeRpc('set_catalog_steam_appids_batch',batch);
  if(saved?.ok!==false && !saved?.rpc_error)return true;
  let all=true;
  for(const row of batch){
    const r=await safeRpc('set_catalog_steam_appid',row.catalog_id,row.steam_appid);
    if(r?.ok===false||r?.rpc_error)all=false;
  }
  return all;
}

const ART_QUEUE_KEY='gamedeck-steam-artwork-queue-v2';
let artRunning=false,lastArtRun=0,artTimer:any=null,artStopped=false;
type ArtQueue={ids:string[];tries:Record<string,number>};
let artMem:ArtQueue|null=null;  // Kicked from the jobs poller; parse localStorage once
function loadArtQueue():ArtQueue{if(artMem)return artMem;try{const j=JSON.parse(localStorage.getItem(ART_QUEUE_KEY)||'{}');artMem={ids:Array.isArray(j?.ids)?j.ids.map(String):[],tries:(j&&typeof j.tries==='object'&&j.tries)||{}};}catch{artMem={ids:[],tries:{}};}return artMem as ArtQueue;}
function saveArtQueue(q:ArtQueue){artMem=q;try{localStorage.setItem(ART_QUEUE_KEY,JSON.stringify(q));}catch{}}
function scheduleArt(ms=1500){if(artStopped||artTimer)return;artTimer=setTimeout(()=>{artTimer=null;if(!artStopped)kickDeferredSteamArtwork();},Math.max(250,ms));}
export function deferSteamArtwork(rows:CatalogGame[],resolved:Map<string,number>){
  if(artStopped)return 0;
  const artRows=rows.filter((g:any)=>resolved.get(String(g.id))&&steamPresentationKinds(g).length>0),q=loadArtQueue(),seen=new Set(q.ids);
  for(const g of artRows){const id=String(g.id);if(!seen.has(id)){seen.add(id);q.ids.push(id);}}saveArtQueue(q);scheduleArt(250);return artRows.length;
}
// An unreachable backend backs off (4 s → 5 min) instead of retrying every 4 s,
// and the queue is parked while a game runs (resumed 5 s after it ends).
const ART_MIN_MS=4000,ART_MAX_MS=300000;
let artBackoff=ART_MIN_MS;
export function kickDeferredSteamArtwork(){
  if(artStopped||artRunning)return;const q=loadArtQueue();if(!q.ids.length)return;
  if(afterGame('deferred-artwork',kickDeferredSteamArtwork)){worker.held();return;}
  // Steam rebuilds its library/focus graph after SetCustomArtwork. Never mutate assets
  // while the user is actively navigating; resume a few seconds after the last input.
  if(uiRecentlyActive(3000)){worker.waited();scheduleArt(1500);return;}
  const wait=artBackoff-(Date.now()-lastArtRun);if(wait>0){scheduleArt(wait);return;}artRunning=true;lastArtRun=Date.now();worker.ran();
  let failure=false;
  void (async()=>{try{const ids=q.ids.slice(0,3),rows:any=await safeRpcWithin(12000,'get_catalog_steam_projection',ids);if(!Array.isArray(rows)){failure=true;return;}const by=new Map(rows.map((g:any)=>[String(g.id),g]));
    for(const id of ids){if(artStopped||worker.held()||uiRecentlyActive(1800))break;const g:any=by.get(id),appId=Number(g?.steam_appid||0);const kinds=steamPresentationKinds(g);let ok=!kinds.length||!appId,backend=false;try{if(!ok){const r:any=await applyArtwork(appId,g,false,kinds);if(r?.deferred)break;backend=!!r?.backend_unavailable;ok=!backend&&(Number(r?.applied||0)+Number(r?.skipped||0))>=kinds.length;}}catch(e){console.warn('[GameDeck] deferred artwork',id,sanitizeFrontendError(e));}
      if(backend){failure=true;break;}if(ok||Number(q.tries[id]||0)>=2){q.ids=q.ids.filter(x=>x!==id);delete q.tries[id];}else{q.tries[id]=Number(q.tries[id]||0)+1;q.ids=[...q.ids.filter(x=>x!==id),id];}await new Promise<void>((resolve)=>setTimeout(resolve,0));}
    saveArtQueue(q);
  }finally{artRunning=false;artBackoff=failure?Math.min(ART_MAX_MS,artBackoff*2):ART_MIN_MS;if(!artStopped&&loadArtQueue().ids.length)scheduleArt(Math.max(500,artBackoff-(Date.now()-lastArtRun)));}})();
}
const worker=registerWorker('deferred-artwork','pause','gives Steam the images that were put off');
export function startDeferredSteamArtwork(){artStopped=false;worker.start();startSteamArtworkWrites();}
export function stopDeferredSteamArtwork(){artStopped=true;worker.stop();if(artTimer){clearTimeout(artTimer);artTimer=null;}}

registerTelemetrySource('steam_artwork_queue',()=>({pending:loadArtQueue().ids.length,retry_in_ms:artBackoff,paused:worker.inGame(),mode:'portrait-and-landscape'}));
