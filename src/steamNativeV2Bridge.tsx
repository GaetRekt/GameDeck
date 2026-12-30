import { useLayoutEffect, useRef, useState } from 'react';
import { NativeSearchArtwork } from './core/nativeSearchArtwork';
import { createSteamSearchSurface, sameSearchPortal } from './core/steamSearchSurface';
import { createPortal } from 'react-dom';
import { routerHook } from '@decky/api';
import { sanitizeFrontendError } from './core/frontendError';
import { catalogByStoreAppId, type CatalogGame } from './steamCatalog';
import { rpc } from './steamCatalogState';
import { SearchPanel, SearchResult, StoreOffer } from './steamNativeV2Offers';
import { guarded } from './components/errorBoundary';
import { outsideGames, steamUiIdle } from './core/gameActivity';
import { onCapture } from './core/inputBus';
import {
  HOST_SEARCH, HOST_STORE, nativeV2Status, storeAppIdFromLocation,
  isSearchSurface, queryFromSurface, mountHost, dropHost, setSnapshot, nativeBridgeSnapshot, surfaceGate,
} from './steamNativeV2State';
import { gx } from './core/gdLook';

type Handle = { remove: () => void };
const GLOBAL_NATIVE_V2='gamedeck-steam-native-v2-global';

function SteamNativeV2GlobalBridge(){
  const realmRef=useRef<HTMLDivElement|null>(null);
  const [searchPortal,setSearchPortal]=useState<{host:HTMLElement;rows:any[];query:string}|null>(null);
  const [storePortal,setStorePortal]=useState<{host:HTMLElement;game:CatalogGame;appId:number}|null>(null);
  useLayoutEffect(()=>{
    const doc=realmRef.current?.ownerDocument||null;
    nativeV2Status.mounted=true;nativeV2Status.steamDocument=!!doc;nativeV2Status.lastError='';
    if(!doc){nativeV2Status.lastError='Steam ownerDocument unavailable';console.warn('[GameDeck] Steam Native V2: Steam ownerDocument unavailable');return()=>{nativeV2Status.mounted=false;nativeV2Status.steamDocument=false;};}
    const win=doc.defaultView;
    if(!win){nativeV2Status.lastError='Steam window unavailable';console.warn('[GameDeck] Steam Native V2: Steam window unavailable');return()=>{nativeV2Status.mounted=false;nativeV2Status.steamDocument=false;};}
    nativeV2Status.href=win.location?.href||'';
    let searchRows:any[]=[],searchQuery='';const place=createSteamSearchSurface(doc,HOST_SEARCH);
    const placeSearch=()=>{const next=place(searchRows,searchQuery);setSearchPortal(old=>sameSearchPortal(old,next)?old:next);nativeV2Status.searchHost=!!next;};
    const hideSearch=()=>{setSearchPortal(null);dropHost(doc,HOST_SEARCH);nativeV2Status.searchHost=false;};
    const showSearch=(rows:any[],query:string)=>{
      searchRows=rows;searchQuery=query;placeSearch();setSnapshot({rows:rows.slice(0,8),query});
    };
    const hideStore=()=>{setStorePortal(null);dropHost(doc,HOST_STORE);nativeV2Status.storeHost=false;};
    const showStore=(g:CatalogGame,appId:number)=>{
      const host=mountHost(doc,HOST_STORE,{position:'fixed',right:'28px',top:'90px',zIndex:9999,borderRadius:'7px',background:`color-mix(in srgb,${gx.ink} 95%,transparent)`,boxShadow:`0 8px 26px color-mix(in srgb,${gx.shade} 50%,transparent)`,color:gx.text,border:`1px solid color-mix(in srgb,${gx.text} 14%,transparent)`});
      setStorePortal({host,game:g,appId});setSnapshot({store:{appId,game:g}});nativeV2Status.storeHost=true;
    };
    let stopped=false,timer:any=null,lastQuery='',serial=0,lastEmpty=false,lastStoreKey='';
    let updating=false, pendingUpdate=false;
    const storeLookups=new Map<number,{g:any,at:number}>();
    const lookupStore=async(appId:number)=>{
      const hit=storeLookups.get(appId); if(hit&&Date.now()-hit.at<30000)return hit.g;
      let g=catalogByStoreAppId(appId)||null;
      if(!g){try{g=await rpc('get_catalog_by_store_appid')(appId)||null;}catch{g=null;}}
      storeLookups.set(appId,{g,at:Date.now()});
      if(storeLookups.size>256)for(const id of storeLookups.keys()){storeLookups.delete(id);if(storeLookups.size<=192)break;}
      return g;
    };
    const update=async()=>{
      if(stopped||doc.visibilityState==='hidden'||steamUiIdle(doc))return;
      if(updating){pendingUpdate=true;return;} updating=true;
      try {  // Single flight: a slow RPC must not accumulate overlapping DOM scans.
      nativeV2Status.href=win.location?.href||'';
      const appId=storeAppIdFromLocation(doc);nativeV2Status.lastAppId=appId;
      if(appId){
        const g=await lookupStore(appId); if(stopped||storeAppIdFromLocation(doc)!==appId)return;
        const key=g?`${appId}:${g.id}:${g.installed?1:0}:${g.update_available?1:0}`:'';
        if(g&&(key!==lastStoreKey||!doc.getElementById(HOST_STORE))){showStore(g,appId);lastStoreKey=key;}
        else if(!g){hideStore();lastStoreKey='';}
      }else{hideStore();lastStoreKey='';}
      nativeV2Status.storeHost=!!doc.getElementById(HOST_STORE);
      if(!isSearchSurface(doc)){hideSearch();searchRows=[];searchQuery='';nativeV2Status.lastQuery='';lastQuery='';return;}
      const q=queryFromSurface(doc);nativeV2Status.lastQuery=q;
      if(q.length<2){hideSearch();searchRows=[];searchQuery='';lastQuery=q;return;}
      if(q===lastQuery&&(lastEmpty||searchQuery===q)){placeSearch();if(searchRows.length&&!nativeBridgeSnapshot.rows.length)setSnapshot({rows:searchRows.slice(0,8),query:q});return;}
      hideSearch();searchRows=[];searchQuery='';
      lastQuery=q;const mine=++serial;
      try{let rows;try{rows=await rpc('search_steam_catalog')(q,8);}catch(error:any){if(!/no attribute|unknown method|method not found/i.test(String(error?.message||error)))throw error;rows=await rpc('search_catalog')(q,8);}if(!stopped&&mine===serial&&q===queryFromSurface(doc)){lastEmpty=!(rows&&rows.length);showSearch(rows||[],q);}}catch{lastQuery='';}
      } finally { updating=false; if(pendingUpdate&&!stopped){pendingUpdate=false;schedule();} }
    };
    const schedule=()=>{if(stopped||doc.visibilityState==='hidden'||steamUiIdle(doc)||timer)return;timer=win.setTimeout(()=>{timer=null;void update();},260)};
    const catalogChanged=()=>{storeLookups.clear();lastQuery='';lastEmpty=false;lastStoreKey='';schedule();};
    const onInput=(e:Event)=>{const target=e.target as any;if(target?.tagName==='INPUT'){if(queryFromSurface(doc)!==searchQuery)hideSearch();schedule()}};
    const offInput=onCapture(doc,['input','change'],onInput,'steamNativeV2Bridge');doc.addEventListener('visibilitychange',schedule);
    win.addEventListener('popstate',schedule);win.addEventListener('hashchange',schedule);win.addEventListener('gamedeck-catalog-changed',catalogChanged);if(window!==win)window.addEventListener('gamedeck-catalog-changed',catalogChanged);
    // Steam can change hundreds of DOM nodes per second on unrelated pages. The
    // global bridge only needs those mutations on store/search surfaces; input and
    // route events still wake it immediately everywhere.
    const nativeSurface=()=>!!storeAppIdFromLocation(doc)||isSearchSurface(doc)||!!lastQuery;
    const Obs=(win as any).MutationObserver||MutationObserver;
    const gate=surfaceGate(nativeSurface,win,()=>schedule());
    const obs=new Obs((records:MutationRecord[])=>{
      if(!gate.seen())return;
      if(records.every((r)=>{const t=r.target as Element;return !!t?.closest?.(`#${HOST_STORE},#${HOST_SEARCH}`);} ))return;
      schedule();
    });
    let periodic:any=null;const periodicLoop=()=>{if(stopped)return;if(nativeSurface())void update();
      const activeMs=doc.visibilityState==='hidden'||steamUiIdle(doc)?15000:1500;
      periodic=win.setTimeout(periodicLoop,nativeSurface()?activeMs:Math.max(12000,activeMs));
    };// Observer and periodic pass are off during a game (outsideGames); one pass when it ends.
    const offGame=outsideGames(()=>{obs.observe(doc.getElementById('root')||doc.documentElement||doc.body,{subtree:true,childList:true});periodic=win.setTimeout(periodicLoop,1500);return()=>{obs.disconnect();win.clearTimeout(periodic);};},schedule);schedule();
    return()=>{
      stopped=true;serial++;win.clearTimeout(timer);win.clearTimeout(periodic);obs.disconnect();gate.stop();offGame();
      offInput();doc.removeEventListener('visibilitychange',schedule);win.removeEventListener('popstate',schedule);win.removeEventListener('hashchange',schedule);
      win.removeEventListener('gamedeck-catalog-changed',catalogChanged);if(window!==win)window.removeEventListener('gamedeck-catalog-changed',catalogChanged);
      dropHost(doc,HOST_SEARCH);dropHost(doc,HOST_STORE);nativeV2Status.mounted=false;nativeV2Status.steamDocument=false;nativeV2Status.searchHost=false;nativeV2Status.storeHost=false;
    };
  },[]);
  return <>
    <div ref={realmRef} data-gamedeck-steam-native-v2-realm="1" style={{position:'fixed',left:-10000,top:-10000,width:1,height:1,opacity:0,pointerEvents:'none'}}/>
    <NativeSearchArtwork realm={realmRef}/>
    {searchPortal&&searchPortal.host.isConnected&&createPortal(guarded('recherche Steam',<SearchPanel rows={searchPortal.rows} query={searchPortal.query} renderItem={row=><SearchResult key={row.id} row={row} tile/>}/>,true),searchPortal.host)}
    {storePortal&&storePortal.host.isConnected&&createPortal(guarded('magasin Steam',<StoreOffer overlay initial={storePortal.game} appId={storePortal.appId}/>,true),storePortal.host)}
  </>;
}

export function applySteamNativeV2Bridges(): Handle {
  try{routerHook.removeGlobalComponent(GLOBAL_NATIVE_V2);}catch{}
  try{routerHook.addGlobalComponent(GLOBAL_NATIVE_V2,SteamNativeV2GlobalBridge);console.info('[GameDeck] Steam Native V2 global bridge registered');}
  catch(e){const safe=sanitizeFrontendError(e);nativeV2Status.lastError=safe;console.warn('[GameDeck] Steam Native V2 registration failed',safe);}
  return {remove:()=>{try{routerHook.removeGlobalComponent(GLOBAL_NATIVE_V2);}catch{}}};
}
