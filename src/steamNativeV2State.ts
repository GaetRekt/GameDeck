import type React from 'react';
import { registerTelemetrySource } from './core/frontendTelemetry'; import { mainWindow } from './ui/steamInternals';

export const HOST_SEARCH = 'gamedeck-steam-search-host';
export const HOST_STORE = 'gamedeck-steam-store-offer';
export const nativeV2Status={mounted:false,steamDocument:false,searchHost:false,storeHost:false,lastQuery:'',lastAppId:0,href:'',lastError:''};
registerTelemetrySource('steam_native_v2',()=>({...nativeV2Status}));
export function getSteamNativeV2BridgeStatus(){return {...nativeV2Status};}

export function currentPath(doc:Document) {
  const win=doc.defaultView;
  return `${win?.location?.pathname || ''}${win?.location?.hash || ''}`;
}
export function storeAppIdFromLocation(doc:Document) {
  const win=doc.defaultView;
  const text = `${win?.location?.href || ''} ${currentPath(doc)}`;
  const m = text.match(/(?:\/store\/app\/|store\.steampowered\.com\/app\/)(\d+)/i);
  return m ? Number(m[1]) : 0;
}
export function searchInput(doc:Document): HTMLInputElement | null {
  const selectors = ['input[type="search"]','input[aria-label*="search" i]','input[aria-label*="recher" i]','input[placeholder*="search" i]','input[placeholder*="recher" i]'];
  for (const selector of selectors) {
    for (const el of Array.from(doc.querySelectorAll<HTMLInputElement>(selector))) {
      // Steam's memory router keeps /index.html while replacing page DOM. Only a
      // visible native field identifies Search; our Store has its own search box.
      if (el.closest('[data-gd-store-shell],[data-gamedeck-search-panel]')) continue;
      const box=el.getBoundingClientRect();
      if (box.width>0 && box.height>0) return el;
    }
  }
  return null;
}
/** Steam's route in game mode (« /library/home », « /search »), from its main window's history; '' when not said. */
export function steamRoute():string{try{const p=mainWindow()?.m_history?.location?.pathname;return typeof p==='string'?p:'';}catch{return '';}}
/** The field's layout was read at every batch of changes, even on the home (101–131 ms
 * a pass). Steam's route first: not « /search », not search, nothing measured; the field only when the route is unknown. */
export function isSearchSurface(doc:Document) {
  const p=currentPath(doc).toLowerCase(),route=steamRoute().toLowerCase();
  return p.includes('/search') || p.includes('search?') || (route ? route.startsWith('/search') : !!searchInput(doc));
}
/** « Is this a search or a store page? » reads the layout (a field counts when it is visible), and both observers
 * asked it at every change of Steam's document — hundreds per second while a page opens, each one forcing a layout
 * (13 ms measured while a page of another plugin opened). The answer is kept for `ms`; a « no »
 * given from memory is asked again once after that time, so a page that became one is not missed. */
export function surfaceGate(check:()=>boolean, win:Window, wake:()=>void, ms=300) {
  let at=-Infinity, value=false, again:number|null=null;
  const now=()=>win.performance?.now?.()??Date.now();
  const ask=()=>{at=now();value=!!check();return value;};
  return {
    seen():boolean {
      if(now()-at>=ms)return ask();
      if(!value&&again===null)again=win.setTimeout(()=>{again=null;if(ask())wake();},ms);
      return value;
    },
    stop() { if(again!==null){win.clearTimeout(again);again=null;} },
  };
}
export function queryFromSurface(doc:Document) {
  const inp=searchInput(doc);
  if(inp?.value?.trim())return inp.value.trim();
  try{
    const u=new URL(doc.defaultView?.location?.href || '');
    return (u.searchParams.get('q')||u.searchParams.get('query')||u.searchParams.get('term')||'').trim();
  }catch{return ''}
}
export function mountHost(doc:Document,id:string, style:React.CSSProperties){
  let host=doc.getElementById(id) as HTMLDivElement|null;
  if(!host){host=doc.createElement('div');host.id=id;(doc.body||doc.documentElement).appendChild(host);}
  Object.assign(host.style,style as any);
  return host;
}

export const nativeBridgeSnapshot:{version:number;query:string;rows:any[];store:{appId:number;game:any}|null;at:number}={version:0,query:'',rows:[],store:null,at:0};
const snapshotListeners=new Set<()=>void>();
export function subscribeNativeBridgeSnapshot(cb:()=>void){snapshotListeners.add(cb);return()=>{snapshotListeners.delete(cb);};}
export function setSnapshot(patch:Partial<typeof nativeBridgeSnapshot>){
  Object.assign(nativeBridgeSnapshot,patch,{version:nativeBridgeSnapshot.version+1,at:Date.now()});
  for(const cb of [...snapshotListeners]){try{cb()}catch{}}
}
export function patchSnapshotGame(game:any){
  if(!game?.id)return;
  const rows=nativeBridgeSnapshot.rows.map((r:any)=>r?.id===game.id?{...r,...game}:r);
  const held=nativeBridgeSnapshot.store,store=held&&held.game?.id===game.id?{...held,game:{...held.game,...game}}:held;
  setSnapshot({rows,store});
}
export function dropHost(doc:Document,id:string){
  doc.getElementById(id)?.remove();
  if(id===HOST_SEARCH&&nativeBridgeSnapshot.rows.length)setSnapshot({rows:[],query:''});
  if(id===HOST_STORE&&nativeBridgeSnapshot.store)setSnapshot({store:null});
}
