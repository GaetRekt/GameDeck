import { rpcWithTimeout } from './core/rpc';
import { registerWorker } from './core/backgroundWorkers';
import { afterGame } from './core/gameActivity';
import { uiRecentlyActive } from './core/uiActivity';
import { refreshCatalogCache } from './steamCatalogState';
import { syncCatalogToSteam } from './steamCatalogSync';
import { kickDeferredSteamArtwork } from './steamCatalogSyncFast';
import { registerTelemetrySource } from './core/frontendTelemetry';
import { sanitizeFrontendError } from './core/frontendError';

let snapshot:any={phase:'idle',active:false,done:0,total:0};
let lastDoneJob='',legacyChecked=false;
const eventName='gamedeck-steam-population-status';
const clientId=`steam-agent-${Date.now().toString(36)}-${Math.random().toString(36).slice(2,10)}`;

function publish(value:any){
  if(value&&typeof value==='object')snapshot={...snapshot,...value};
  try{window.dispatchEvent(new CustomEvent(eventName,{detail:snapshot}));}catch{}
}
export function steamCatalogPopulationSnapshot(){return {...snapshot};}
export const STEAM_CATALOG_POPULATION_EVENT=eventName;

async function rpc(name:string,args:any[]=[],timeout=12000){return await rpcWithTimeout(name,args,timeout);}

// the worker asked the backend for its status every 5 s for the whole session,
// in game too, although a population only starts from an explicit action (the UI kicks
// the worker) or survives a reload (seen by the first poll). Idle now polls every 2 min,
// a running game costs nothing until it ends.
const IDLE_POLL_MS=120000,GAME_POLL_MS=15000;
let kickAgent:(()=>void)|null=null;
export function kickSteamCatalogPopulationAgent(){try{kickAgent?.();}catch{}}

export function startSteamCatalogPopulationAgent(){
  let stopped=false,timer:any=null,failures=0,inFlight=false,kicked=false;
  const worker=registerWorker('steam-population','pause','adds the catalogue to Steam, batch by batch');
  const schedule=(ms:number)=>{if(stopped)return;if(timer)clearTimeout(timer);const delay=kicked?250:ms;kicked=false;timer=setTimeout(()=>{timer=null;void run();},Math.max(250,delay));};
  const run=async()=>{if(stopped||inFlight)return;inFlight=true;try{await loop();}finally{inFlight=false;}};
  const kick=()=>{if(stopped)return;if(inFlight){kicked=true;return;}if(timer){clearTimeout(timer);timer=null;}void run();};
  kickAgent=kick;
  const loop=async()=>{
    if(stopped)return;
    // Held by a game, the worker waits for its end (afterGame) instead of re-arming every 15 s.
    if(worker.held()){if(snapshot?.phase==='running')publish({waiting:'game'});if(!afterGame('steam-population',kick))schedule(GAME_POLL_MS);return;}
    try{
      let st:any=await rpc('steam_catalog_population_status',[],8000);publish({waiting:null,...st});failures=0;
      if(!legacyChecked&&st?.phase==='idle'){legacyChecked=true;try{const old=JSON.parse(localStorage.getItem('gamedeck-steam-bulk-add-v1')||'null');if(old&&['running','paused-game'].includes(String(old.status||''))&&old.fingerprint){const migrated:any=await rpc('start_steam_catalog_population',[true,{fingerprint:String(old.fingerprint),cursor:Number(old.cursor||0)}],30000);if(migrated?.ok){localStorage.removeItem('gamedeck-steam-bulk-add-v1');st=migrated.job||st;publish(st);}}}catch{}}
      if(st?.phase!=='running'){schedule(IDLE_POLL_MS);return;}
      if(worker.held()){publish({...st,waiting:'game'});if(!afterGame('steam-population',kick))schedule(GAME_POLL_MS);return;}
      const apps=(window as any).SteamClient?.Apps;
      if(!apps?.AddShortcut){publish({...st,waiting:'steamclient'});schedule(4000);return;}
      const claim:any=await rpc('claim_steam_catalog_population_batch',[clientId,8],15000);
      if(claim?.job)publish(claim.job);
      if(claim?.waiting||claim?.busy||!claim?.lease_id||!Array.isArray(claim?.rows)||!claim.rows.length){schedule(Number(claim?.retry_after||2)*1000);return;}
      const artwork=claim?.job?.artwork!==false;worker.ran();
      const result:any=await syncCatalogToSteam(claim.rows,artwork,undefined,false,true,true,false);
      const stats={synced:Number(result?.synced||0),failed:Number(result?.failed||0)+Number(claim?.missing||0),cleaned:Number(result?.cleaned||0),artwork_deferred:Number(result?.artwork_deferred||0)};
      const committed:any=await rpc('commit_steam_catalog_population_batch',[clientId,claim.lease_id,stats],12000);
      if(committed?.job){publish(committed.job);if(committed.job.phase==='done'&&lastDoneJob!==String(committed.job.job_id||'')){lastDoneJob=String(committed.job.job_id||'');await refreshCatalogCache();kickDeferredSteamArtwork();}}
      schedule(uiRecentlyActive(1200)?1800:700);
    }catch(e){
      failures++;console.warn('[GameDeck] Steam population agent',sanitizeFrontendError(e));
      schedule(Math.min(30000,1500*Math.pow(2,Math.min(4,failures))));
    }
  };
  void run();
  return {remove(){stopped=true;worker.stop();if(kickAgent===kick)kickAgent=null;if(timer){clearTimeout(timer);timer=null;}void rpc('release_steam_catalog_population_lease',[clientId],5000).catch(()=>{});}};
}

registerTelemetrySource('steam_catalog_population',()=>({...snapshot,agent:true,client:clientId.slice(-8)}));
