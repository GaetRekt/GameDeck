import { useLayoutEffect, useRef } from 'react';
import { routerHook } from '@decky/api';
import { takeVerifiedSteamFocus } from './core/steamFocus';
import { registerTelemetrySource } from './core/frontendTelemetry';
import { gameRunning } from './core/gameActivity';
import { onCapture } from './core/inputBus';
import { captureLibraryReturn,isLibrarySurface,isNonSteamAppId,restoreLibraryReturn,routeAppId,uiRoute,type LibraryReturnSnapshot } from './steamLibraryReturnDom';
import { catalogByAppId, catalogCacheState } from './steamCatalogCache';

const GLOBAL='gamedeck-library-return-keeper',KEY='gamedeck-library-return-v2';
// `identified` / `blind`: tiles opened whose app Steam's component gave, or not — all blind means Steam changed its tiles.
const state={mounted:false,savedAppId:0,restores:0,lastResult:'',route:'',identified:0,blind:0};
registerTelemetrySource('steam_library_return',()=>({...state}));
function write(doc:Document,x:LibraryReturnSnapshot){try{doc.defaultView?.sessionStorage?.setItem(KEY,JSON.stringify(x));}catch{}state.savedAppId=x.appid;}
function read(doc:Document):LibraryReturnSnapshot|null{try{const raw=doc.defaultView?.sessionStorage?.getItem(KEY),x=raw?JSON.parse(raw):null;if(!x||Date.now()-Number(x.ts||0)>30*60*1000)return null;return x;}catch{return null;}}
function clear(doc:Document){try{doc.defaultView?.sessionStorage?.removeItem(KEY);}catch{}state.savedAppId=0;}
const RESTORE_MS=5000,WATCH_MAX_MS=10*60*1000;
/** Only GameDeck's own shortcuts are followed: a ROM front-end's or another plugin's shortcut is not GameDeck's to
 * bring back. Somebody else's, as far as can be told: no row in GameDeck's catalogue once
 * it is known, and a program Steam has read that is not one of GameDeck's launchers — its own games and its community
 * clients both start from there. Anything unknown is followed, as before. */
function shortcutProgram(id:number):string|null{try{const exe=(window as any).appDetailsStore?.GetAppDetails?.(id)?.strShortcutExe;return typeof exe==='string'&&exe?exe:null;}catch{return null;}}
const foreign=(id:number)=>{
  if(!isNonSteamAppId(id))return true;
  if(catalogCacheState()!=='loaded'||catalogByAppId(id))return false;
  const exe=shortcutProgram(id);return exe!==null&&!exe.includes('/gamedeck/launchers/');
};
function LibraryReturnRealm(){
  const ref=useRef<HTMLDivElement|null>(null);
  useLayoutEffect(()=>{const doc=ref.current?.ownerDocument,ownerWin=doc?.defaultView;if(!doc||!ownerWin)return;const routeWin=typeof window!=='undefined'?window:ownerWin;state.mounted=true;let timer:any=null,stopped=false,started=0,homeSince=0,scrolled=false;
    const stop=()=>{if(timer){ownerWin.clearTimeout(timer);timer=null;}};
    const finish=(result:string,drop=true)=>{stop();if(drop)clear(doc);state.lastResult=result;};
    // Steam goes on laying the library out after the tile has the focus, and puts the grid back at its top: the tile
    // then had the focus out of sight, or — further down 14 000 tiles — was no longer drawn at all and the focus was
    // lost. For two seconds, unless the player touches anything, the grid and the focus
    // are put back on the exact tile.
    const HOLD=['vgp_onbuttondown','pointerdown','keydown','wheel'];
    const settle=(x:LibraryReturnSnapshot)=>{let n=0,calm=0,touched=false;const touch=()=>{touched=true;};
      const offHold=onCapture(doc,HOLD,touch,'steamLibraryReturn');
      const again=()=>{
        // Eight passes at most; over as soon as the tile was found in sight with the focus twice in a row.
        if(stopped||touched||calm>=2||n++>=8||!isLibrarySurface(uiRoute(doc))){offHold();return;}
        try{const r=restoreLibraryReturn(doc,x,true);
          if(r.done&&r.tile){
            const focused=r.tile.classList.contains('gpfocus')||!!r.tile.querySelector('.gpfocus'),box=r.tile.getBoundingClientRect(),inSight=box.bottom<=ownerWin.innerHeight&&box.top>=0;
            if(!focused)takeVerifiedSteamFocus(r.tile);
            if(!inSight)r.tile.scrollIntoView({block:'center',inline:'nearest'});
            calm=focused&&inSight?calm+1:0;
          }else calm=0;}catch{calm=0;}
        ownerWin.setTimeout(again,250);};
      ownerWin.setTimeout(again,250);};
    const watch=()=>{stop();if(stopped)return;const x=read(doc);if(!x)return;const path=uiRoute(doc);state.route=path;if(!started)started=Number(x.ts||Date.now());
      if(gameRunning()){finish('game-started');return;}
      const opened=routeAppId(path);
      if(opened){if(foreign(opened)){finish(isNonSteamAppId(opened)?'foreign-shortcut':'steam-app');return;}if(!x.appid){x.appid=opened;write(doc,x);}homeSince=0;scrolled=false;if(Date.now()-started>WATCH_MAX_MS){finish('expired');return;}timer=ownerWin.setTimeout(watch,1500);return;}
      if(isLibrarySurface(path)){if(!x.appid){if(Date.now()-started>3000){finish('no-navigation');return;}timer=ownerWin.setTimeout(watch,120);return;}if(!homeSince)homeSince=Date.now();const r=restoreLibraryReturn(doc,x,scrolled);scrolled=r.scrolled;if(r.done&&r.tile){takeVerifiedSteamFocus(r.tile);if(r.scroller){r.scroller.scrollTop=x.scrollTop;r.scroller.scrollLeft=x.scrollLeft;}state.restores++;finish('restored');settle(x);return;}if(Date.now()-homeSince>RESTORE_MS){finish('tile-not-rendered');return;}timer=ownerWin.setTimeout(watch,120);return;}
      if(Date.now()-started>WATCH_MAX_MS){finish('expired');return;}timer=ownerWin.setTimeout(watch,1500);};
    const onRoute=()=>{if(read(doc))watch();};
    const onClick=(e:any)=>{if(!isLibrarySurface(uiRoute(doc)))return;const x=captureLibraryReturn(e?.target as HTMLElement|null);if(!x)return;if(x.appid)state.identified++;else state.blind++;if(x.appid&&foreign(x.appid)){finish('foreign-tile');return;}write(doc,x);started=x.ts;homeSince=0;scrolled=false;state.lastResult=x.appid?'saved':'saved-pending-route';watch();};
    // A tile opened with the controller is no click: Steam sends `vgp_onok` to the tile (read on a console;
    // otherwise only a mouse or a finger is followed, and B came back to the top of 14 000 tiles).
    const offClick=onCapture(doc,['click','vgp_onok'],onClick,'steamLibraryReturn');ownerWin.addEventListener('popstate',onRoute);ownerWin.addEventListener('hashchange',onRoute);if(routeWin!==ownerWin){routeWin.addEventListener('popstate',onRoute);routeWin.addEventListener('hashchange',onRoute);}if(read(doc))watch();
    return()=>{stopped=true;stop();offClick();ownerWin.removeEventListener('popstate',onRoute);ownerWin.removeEventListener('hashchange',onRoute);if(routeWin!==ownerWin){routeWin.removeEventListener('popstate',onRoute);routeWin.removeEventListener('hashchange',onRoute);}state.mounted=false;};
  },[]);
  return <div ref={ref} data-gamedeck-library-return-realm="1" style={{position:'fixed',left:-10000,top:-10000,width:1,height:1,opacity:0,pointerEvents:'none'}}/>;
}
export const LibraryReturnRealmForTest=LibraryReturnRealm;
export function applySteamLibraryReturnKeeper(){try{routerHook.removeGlobalComponent(GLOBAL);}catch{}try{routerHook.addGlobalComponent(GLOBAL,LibraryReturnRealm);}catch{}return{remove:()=>{try{routerHook.removeGlobalComponent(GLOBAL);}catch{}}};}
