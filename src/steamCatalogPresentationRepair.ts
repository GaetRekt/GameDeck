import { steamPresentationKinds, currentSteamAccountId, steamArtworkPriority } from './core/steamArtworkPolicy';
import { shortcutName } from './core/shortcutName';
import type { CatalogGame } from './steamCatalogState';
import { GD_LAUNCHER_MARKER, normalizeSteamPath, sessionOwnsCatalogAppId, shortcutInfo, steamShortcutLooksGameDeck, safeRpcWithin } from './steamCatalogState';
import { applyArtwork } from './steamCatalogArtwork';
import { sanitizeFrontendError } from './core/frontendError';
import { afterGame } from './core/gameActivity';
import { registerWorker } from './core/backgroundWorkers';
import { uiRecentlyActive } from './core/uiActivity';
import { requeueGivenUp, requeueWideCover } from './core/steamCoverRetry';
import { tr } from './core/i18n';

const CHECKPOINT_KEY='gamedeck-steam-presentation-repair-v1';

type RepairProgress={phase:'names'|'artworks';done:number;total:number;current?:string};
type Checkpoint={done:Record<string,string>};
const artFingerprint=(g:CatalogGame)=>JSON.stringify({formats:2,account:currentSteamAccountId(),cover:g.artwork?.cover||'',header:g.artwork?.header||g.artwork?.hero||''});
function loadCheckpoint():Checkpoint{
  try{const raw=localStorage.getItem(CHECKPOINT_KEY);const j=raw?JSON.parse(raw):{};return {done:(j&&typeof j.done==='object'&&j.done)||{}};}catch{return {done:{}};}
}
function saveCheckpoint(cp:Checkpoint){try{localStorage.setItem(CHECKPOINT_KEY,JSON.stringify(cp));}catch{}}
function clearCheckpoint(){try{localStorage.removeItem(CHECKPOINT_KEY);}catch{}}
const yieldUi=()=>new Promise<void>((resolve)=>setTimeout(resolve,0));

export async function nameMayBePatched(g:CatalogGame,appId:number){
  if(g?.steam_native_link || g?.adopted_shortcut || g?.adopted_external)return false;
  if(sessionOwnsCatalogAppId(appId)||steamShortcutLooksGameDeck(appId)===true)return true;
  try{const d=await shortcutInfo(appId,true);const exe=normalizeSteamPath(d?.executable);return !!exe&&(exe.includes(GD_LAUNCHER_MARKER)||exe.includes('/gamedeck/launchers/'));}catch{return false;}
}

/** A name Steam already shows is neither checked further nor written again: each write makes Steam save its
 * shortcut file, and a catalogue shown in Steam holds thousands of entries. */
export function nameShown(g:CatalogGame,appId:number){
  const title=g?.title?shortcutName(g.title):'';   // Never a separator left at the end of a cut title
  try{return !!title&&String((window as any).appStore?.GetAppOverviewByAppID?.(appId)?.display_name??'')===title;}catch{return false;}
}

export async function repairSteamPresentation(rows:CatalogGame[],onProgress?:(p:RepairProgress)=>void){
  const apps=(window as any).SteamClient?.Apps;
  if(!apps)return {ok:false,error:tr('SteamClient.Apps indisponible','SteamClient.Apps unavailable'),names:0,artworks:0,failed:0,stopped:''};
  const targets=rows.filter((g:any)=>(!g?.stale||!!g?.installed||!!g?.adopted_shortcut||!!g?.steam_native_link)&&Number(g?.steam_appid||0)>0);
  const artTargets=targets.filter((g:any)=>!g?.steam_native_link&&steamPresentationKinds(g).length>0);
  let names=0,artworks=0,failed=0;
  const progressStep=Math.max(1,Math.ceil(targets.length/200));
  for(let i=0;i<targets.length;i++){
    const g=targets[i],appId=Number(g.steam_appid||0);
    if(i===0||i%progressStep===0)onProgress?.({phase:'names',done:i,total:targets.length,current:String(g.title||'')});
    try{
      if(nameShown(g,appId))names++;
      else if(await nameMayBePatched(g,appId) && typeof apps.SetShortcutName==='function'){
        apps.SetShortcutName(appId,shortcutName(g.title));names++;
      }
    }catch(e){failed++;console.warn('[GameDeck] steam name repair',g.id,sanitizeFrontendError(e));}
    if((i&63)===63)await yieldUi();
  }
  onProgress?.({phase:'names',done:targets.length,total:targets.length});

  const cp=loadCheckpoint();
  // An artwork RPC that times out (slow CDN, 25 s bridge limit) used to be treated
  // as « backend unavailable » and stopped the whole run at that game (9/122).
  // One game's failure is now isolated: a cheap liveness probe decides whether the backend
  // is really gone; three consecutive per-game RPC failures with a live backend stop the
  // run as a network problem. The checkpoint keeps every finished game either way.
  let stopped:''|'backend'|'network'='',rpcStreak=0;
  for(let i=0;i<artTargets.length;i++){
    const g=artTargets[i],fp=artFingerprint(g);
    onProgress?.({phase:'artworks',done:i,total:artTargets.length,current:String(g.title||'')});
    if(cp.done[String(g.id)]===fp){artworks++;continue;}
    await safeRpcWithin(5000,'log_client',`steam presentation artwork start ${String(g.id)} ${String(g.title||'').slice(0,120)}`);
    try{
      const ar:any=await applyArtwork(Number(g.steam_appid||0),g,true,steamPresentationKinds(g));
      if(ar?.backend_unavailable){
        failed++;
        const probe:any=await safeRpcWithin(8000,'log_client',`steam presentation artwork rpc failed ${String(g.id)} · ${sanitizeFrontendError(ar?.error||'').slice(0,160)}`);
        if(probe?.rpc_error||probe?.ok===false){stopped='backend';break;}
        if(++rpcStreak>=3){stopped='network';await safeRpcWithin(5000,'log_client','steam presentation stopped after 3 consecutive artwork RPC failures (network/CDN)');break;}
        continue;
      }
      rpcStreak=0;
      if(ar?.deferred){failed++;break;}
      if(ar?.ok===false||Number(ar?.applied||0)+Number(ar?.skipped||0)<steamPresentationKinds(g).length){failed++;continue;}
      cp.done[String(g.id)]=fp;saveCheckpoint(cp);artworks++;
      await safeRpcWithin(5000,'log_client',`steam presentation artwork done ${String(g.id)}`);
    }catch(e){
      failed++;
      const safe=sanitizeFrontendError(e);
      console.warn('[GameDeck] steam artwork repair',g.id,safe);
      await safeRpcWithin(5000,'log_client',`steam presentation artwork failed ${String(g.id)} ${safe}`);
    }
    await yieldUi();
  }
  onProgress?.({phase:'artworks',done:artTargets.length,total:artTargets.length});
  if(failed===0)clearCheckpoint();
  return {ok:failed===0,names,artworks,failed,total_names:targets.length,total_artworks:artTargets.length,resumable:failed>0,stopped};
}


const AUTO_KEY='gamedeck-steam-presentation-auto-v3';
type AutoState={rev:5;ids:string[];name:number;cover:number;seen:Record<string,string>;wanted:Record<string,string>;tries?:Record<string,number>;retried?:Record<string,number>};
// Bounded work. A cover that keeps failing (dead image URL) is retried at most
// AUTO_MAX_TRIES passes, then left alone until its title/cover changes; an unreachable
// backend backs off exponentially; nothing runs while a game is running.
const AUTO_MIN_MS=4000,AUTO_MAX_MS=300000,AUTO_MAX_TRIES=3;
let autoSeedAccount=0;
let autoRunning=false,lastAuto=0,autoTimer:any=null,autoMem:AutoState|null=null,autoSeedRows:CatalogGame[]|null=null,autoBackoff=AUTO_MIN_MS,autoStopped=false;
const autoFresh=():AutoState=>({rev:5,ids:[],name:0,cover:0,seen:{},wanted:{},tries:{}});
function autoLoad():AutoState{if(autoMem)return autoMem;try{const j=JSON.parse(localStorage.getItem(AUTO_KEY)||'{}');if((j?.rev===3||j?.rev===4||j?.rev===5)&&Array.isArray(j.ids)&&j.seen&&j.wanted)autoMem={...j,rev:5};else autoMem=autoFresh();}catch{autoMem=autoFresh();}if(!autoMem!.tries||typeof autoMem!.tries!=='object')autoMem!.tries={};return autoMem as AutoState;}
function autoSave(s:AutoState){autoMem=s;try{localStorage.setItem(AUTO_KEY,JSON.stringify(s));}catch{}}
function scheduleAuto(ms=1200){if(autoStopped||autoTimer)return;autoTimer=setTimeout(()=>{autoTimer=null;if(!autoStopped)kickSteamPresentationAutoRepair();},Math.max(250,ms));}
function hashRepair(raw:string){let h=2166136261;for(let i=0;i<raw.length;i++){h^=raw.charCodeAt(i);h=Math.imul(h,16777619);}return (h>>>0).toString(36);}
function legacyRepairFingerprint(g:any){return hashRepair(`${String(g?.title||'')}\0${String(g?.artwork?.cover||'')}`);}
function repairFingerprint(g:any){return 'portrait-wide-v1:'+currentSteamAccountId()+':'+legacyRepairFingerprint(g)+':'+hashRepair(String(g?.artwork?.header||g?.artwork?.hero||''));}
export function seedSteamPresentationAutoRepair(rows:CatalogGame[]){
  if(autoStopped)return;
  const account=currentSteamAccountId();
  if(autoSeedRows===rows&&autoSeedAccount===account)return;autoSeedRows=rows;autoSeedAccount=account;const s=autoLoad(),queued=new Set(Object.keys(s.wanted));let changed=false;
  const liveIds=new Set<string>();
  const candidates=(rows||[]).filter((x:any)=>!x?.steam_native_link&&!x?.adopted_shortcut&&!x?.adopted_external&&Number(x?.steam_appid||0)>=0x80000000&&!x?.stale);
  candidates.sort((a,b)=>steamArtworkPriority(b)-steamArtworkPriority(a));
  for(const g of candidates){
    const id=String((g as any).id);if(id)liveIds.add(id);const fp=repairFingerprint(g);if(!id)continue;
    // Avoid migrating thousands of untouched placeholders to repair one recent tile.
    if(s.seen[id]===legacyRepairFingerprint(g)&&!g.installed&&steamArtworkPriority(g)===0)continue;
    // A cover-only checkpoint cannot certify the recent-game landscape slot.
    if(s.wanted[id]&&s.wanted[id]!==fp){s.wanted[id]=fp;changed=true;}
    // Given up on, but Steam still has no cover — again, at most once a day (these rows carry no pictures: the
    // cover pass reads the full row and skips a game that has none to give)
    if(s.seen[id]===fp&&requeueGivenUp(s,id,fp,Number((g as any).steam_appid||0)))changed=true;
    if(requeueWideCover(s,id,fp,Number((g as any).steam_appid||0),wideCovers))changed=true;   // A banner in the portrait slot
    if(s.seen[id]===fp)continue;
    if(queued.has(id))continue;
    s.ids.push(id);s.wanted[id]=fp;queued.add(id);changed=true;
  }
  if(rows?.length){for(const bag of [s.seen,s.wanted,s.tries||{},s.retried||{}])for(const id of Object.keys(bag))if(!liveIds.has(id)){delete bag[id];changed=true;}s.ids=s.ids.filter(id=>liveIds.has(id));s.name=Math.min(s.name,s.ids.length);s.cover=Math.min(s.cover,s.ids.length);}
  if(changed){autoSave(s);scheduleAuto(250);}
}
export function steamPresentationAutoRepairStatus(){const s=autoLoad();const art=[Math.min(s.cover,s.ids.length),s.ids.length];return {pending:s.ids.length>0,names:[Math.min(s.name,s.ids.length),s.ids.length],artworks:art,covers:art,paused:worker.inGame(),retry_in_ms:autoBackoff,upgrade_count:0,mode:'portrait-and-landscape'};}
export function kickSteamPresentationAutoRepair(){
  if(autoStopped||autoRunning)return;const state=autoLoad();if(!state.ids.length)return;
  if(afterGame('presentation-repair',kickSteamPresentationAutoRepair)){worker.held();return;}
  if(uiRecentlyActive(3000)){worker.waited();scheduleAuto(1500);return;}
  const wait=autoBackoff-(Date.now()-lastAuto);if(wait>0){scheduleAuto(wait);return;}autoRunning=true;lastAuto=Date.now();worker.ran();
  let failure=false;const tries=state.tries||(state.tries={});
  void (async()=>{try{
    const apps=(window as any).SteamClient?.Apps;if(!apps){failure=true;return;}
    if(state.name<state.ids.length){
      const ids=state.ids.slice(state.name,state.name+32),rows:any=await safeRpcWithin(12000,'get_catalog_steam_projection',ids);if(!Array.isArray(rows)){failure=true;return;}
      const by=new Map(rows.map((g:any)=>[String(g.id),g]));
      for(const id of ids){if(autoStopped||worker.held()||uiRecentlyActive(1200))break;const g:any=by.get(id);if(g){const appId=Number(g.steam_appid||0);if(appId&&!nameShown(g,appId)&&await nameMayBePatched(g,appId))try{apps.SetShortcutName?.(appId,shortcutName(g.title));}catch{}}state.name++;if((state.name&7)===0)await yieldUi();}
      autoSave(state);
    }
    if(state.cover<state.ids.length&&!worker.held()){
      const ids=state.ids.slice(state.cover,state.cover+3),rows:any=await safeRpcWithin(12000,'get_catalog_steam_projection',ids);if(!Array.isArray(rows)){failure=true;return;}
      const by=new Map(rows.map((g:any)=>[String(g.id),g]));
      for(const id of ids){
        if(autoStopped||worker.held()||uiRecentlyActive(1800))break;
        const g:any=by.get(id);let applied=true;
        if(g){const appId=Number(g.steam_appid||0);if(appId&&await nameMayBePatched(g,appId)&&steamPresentationKinds(g).length)try{const r:any=await applyArtwork(appId,g,false,steamPresentationKinds(g));if(r?.deferred)break;if(r?.backend_unavailable){failure=true;break;}applied=(Number(r?.applied||0)+Number(r?.skipped||0))>=steamPresentationKinds(g).length;}catch{applied=false;}}
        if(applied){state.seen[id]=state.wanted[id]||repairFingerprint(g);delete tries[id];}
        else if((tries[id]=Number(tries[id]||0)+1)>=AUTO_MAX_TRIES){state.seen[id]=state.wanted[id]||repairFingerprint(g);delete tries[id];console.warn('[GameDeck] steam cover repair abandonné après',AUTO_MAX_TRIES,'essais',id);}
        state.cover++;await yieldUi();
      }
      autoSave(state);
    }
    if(state.name>=state.ids.length&&state.cover>=state.ids.length){const retry=state.ids.filter(id=>state.seen[id]!==state.wanted[id]);if(retry.length){state.ids=retry;state.name=0;state.cover=0;state.wanted=Object.fromEntries(retry.map(id=>[id,state.wanted[id]]));}else{state.ids=[];state.name=0;state.cover=0;state.wanted={};state.tries={};autoSeedRows=null;}autoSave(state);}
  }finally{autoRunning=false;autoBackoff=failure?Math.min(AUTO_MAX_MS,autoBackoff*2):AUTO_MIN_MS;if(!autoStopped&&autoLoad().ids.length)scheduleAuto(Math.max(500,autoBackoff-(Date.now()-lastAuto)));}})();
}
const worker=registerWorker('presentation-repair','pause','repairs names and images of the catalogue shortcuts in Steam');
let wideCovers:Set<number>|null=null;
/** Once per start, the shortcuts whose portrait slot holds a landscape picture; the last rows are seeded again. */
async function loadWideCovers(){const account=currentSteamAccountId();if(!account)return;const ids:any=await safeRpcWithin(30000,'landscape_cover_appids',account);if(autoStopped||!Array.isArray(ids))return;wideCovers=new Set(ids.filter((x:any)=>Number.isSafeInteger(x)));if(wideCovers.size&&autoSeedRows){const rows=autoSeedRows;autoSeedRows=null;seedSteamPresentationAutoRepair(rows);}}
export function startSteamPresentationAutoRepair(){autoStopped=false;worker.start();try{localStorage.removeItem('gamedeck-steam-presentation-auto-v2');}catch{}   // 176 000 characters nobody reads any more
  if(!wideCovers)setTimeout(()=>{if(!autoStopped)void loadWideCovers().catch(()=>{});},60000);}
export function stopSteamPresentationAutoRepair(){autoStopped=true;worker.stop();if(autoTimer){clearTimeout(autoTimer);autoTimer=null;}autoSeedRows=null;}

