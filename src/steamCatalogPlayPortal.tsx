import { createPortal } from 'react-dom';
import { useLayoutEffect, useRef, useState, type ReactNode } from 'react';
import { registerTelemetrySource } from './core/frontendTelemetry';
import { traceUi } from './core/uiTrace';
import { findRenderedNativePrimary } from './steamCatalogNativeDom';
import { steamUiIdle } from './core/gameActivity';

export const steamPlayPortalStatus={active:0,appId:0,hostFound:false,placements:0,scans:0,lastError:''};
registerTelemetrySource('steam_play_portal',()=>({...steamPlayPortalStatus}));

function rect(el:HTMLElement):DOMRect|null{try{return el.getBoundingClientRect();}catch{return null;}}

/** Return Steam's rendered Play section from its primary action. */
export function renderedNativePlaySection(primary:HTMLElement):HTMLElement{
  const doc=primary.ownerDocument,view=doc.defaultView;
  const vw=Math.max(320,view?.innerWidth||1920);
  let best=primary,el:HTMLElement|null=primary;
  for(let depth=0;el&&depth<9;depth++,el=el.parentElement){
    if(el.closest('.gd-managed-details-root,[data-gamedeck-play-portal-host="1"]'))break;
    const r=rect(el);if(!r)break;
    const wide=r.width>=Math.min(vw-8,Math.max(520,vw*.58));
    const rowHeight=r.height>=36&&r.height<=260;
    if(wide&&rowHeight)best=el;
    const parent=el.parentElement;if(!parent||parent===doc.body)break;
    const pr=rect(parent);if(!pr)break;
    if(best!==primary&&(pr.height>320||pr.width<r.width*.72))break;
  }
  return best;
}

function ownMutationOnly(records:ArrayLike<MutationRecord>,host:HTMLElement|null):boolean{
  if(!host)return false;
  const rows=Array.from(records||[]);
  return !!rows.length&&rows.every((r)=>{
    if(r.target===host||host.contains(r.target as Node))return true;
    const changed=[...Array.from(r.addedNodes||[]),...Array.from(r.removedNodes||[])];
    return !!changed.length&&changed.every((n)=>n===host||host.contains(n));
  });
}

/**
 * Fallback used only when Steam's Play wrapper is opaque at React-patch time.
 * The GameDeck host stays immediately AFTER the rendered Play section.
 *
 * An earlier version deliberately observes only the Play section's direct parent once anchored.
 * Steam pages mutate continuously (achievements, presence, timers, artwork); observing
 * the whole subtree made the portal rescan hundreds of times per minute and could make
 * its child flash during short Steam rebuilds. A 1.2 s safety pass still recovers when
 * Steam replaces the whole parent without emitting a mutation on the old node.
 */
export function NativePlayPortalFallback({appId,children}:{appId:number;children:ReactNode}){
  const bridgeRef=useRef<HTMLSpanElement|null>(null);
  const [host,setHost]=useState<HTMLElement|null>(null);
  useLayoutEffect(()=>{
    const marker=bridgeRef.current,doc=marker?.ownerDocument;if(!marker||!doc)return;
    steamPlayPortalStatus.active++;steamPlayPortalStatus.appId=appId;steamPlayPortalStatus.lastError='';
    let portalHost:HTMLElement|null=null,playNode:HTMLElement|null=null,observer:MutationObserver|null=null,observed:Node|null=null;
    let raf=0,safety:any=0,alive=true,lastTrace='';
    const request=doc.defaultView?.requestAnimationFrame?.bind(doc.defaultView)||requestAnimationFrame;
    const cancel=doc.defaultView?.cancelAnimationFrame?.bind(doc.defaultView)||cancelAnimationFrame;
    const ensureHost=()=>{
      if(portalHost)return portalHost;
      const h=doc.createElement('div');h.dataset.gamedeckPlayPortalHost='1';h.style.width='100%';h.style.boxSizing='border-box';h.style.position='relative';
      portalHost=h;setHost(h);return h;
    };
    const report=(message:string)=>{if(message===lastTrace)return;lastTrace=message;traceUi('fiche Steam · portail GameDeck',`app ${appId} · ${message}`);};
    const schedule=()=>{if(!alive||raf)return;raf=request(scan);};
    // The safety pass backs off (1.2 s → 10 s) while the placement is stable, 15 s under a running game.
    let safetyMs=1200,misses=0;
    const armSafety=()=>{clearTimeout(safety);if(alive)safety=setTimeout(schedule,steamUiIdle(doc)?15000:safetyMs);};
    const bind=(root:Node|null,subtree:boolean)=>{
      if(!observer||!root||observed===root)return;
      observer.disconnect();observed=root;observer.observe(root,{childList:true,subtree});
    };
    const scan=()=>{
      raf=0;if(!alive)return;steamPlayPortalStatus.scans++;
      try{
        const play=playNode?.isConnected?playNode:findRenderedNativePrimary(marker);
        if(play)playNode=play;
        if(!play){safetyMs=++misses<10?1200:5000;steamPlayPortalStatus.hostFound=false;bind(marker.parentElement||doc.body,true);report('Jouer rendu non trouvé · en attente');armSafety();return;}
        const section=renderedNativePlaySection(play),parent=section.parentElement;
        if(!parent){safetyMs=++misses<10?1200:5000;steamPlayPortalStatus.hostFound=false;report('Jouer trouvé mais conteneur parent absent · en attente');armSafety();return;}
        const h=ensureHost(),next=section.nextSibling;
        if(h.parentElement!==parent||h.previousSibling!==section){parent.insertBefore(h,next);steamPlayPortalStatus.placements++;safetyMs=1200;misses=0;}
        else {safetyMs=Math.min(10000,safetyMs*2);misses=0;}
        steamPlayPortalStatus.hostFound=true;bind(parent,false);
        const r=rect(section);report(`placé après Jouer rendu${r?` @${Math.round(r.left)},${Math.round(r.top)} ${Math.round(r.width)}×${Math.round(r.height)}`:''}`);
      }catch(e:any){safetyMs=1200;steamPlayPortalStatus.hostFound=false;steamPlayPortalStatus.lastError=String(e?.message||e||'erreur portail');report(`erreur · ${steamPlayPortalStatus.lastError}`);}
      armSafety();
    };
    const Mutation=doc.defaultView?.MutationObserver;
    if(Mutation){observer=new Mutation((records)=>{if(!ownMutationOnly(records,portalHost))schedule();});bind(marker.parentElement||doc.body,true);}
    scan();
    return()=>{
      alive=false;clearTimeout(safety);if(raf){try{cancel(raf);}catch{}}observer?.disconnect();observed=null;
      try{portalHost?.remove();}catch{}setHost(null);
      steamPlayPortalStatus.active=Math.max(0,steamPlayPortalStatus.active-1);if(!steamPlayPortalStatus.active)steamPlayPortalStatus.hostFound=false;
    };
  },[appId]);
  return <>
    <span ref={bridgeRef} aria-hidden="true" data-gamedeck-play-portal-bridge="1" style={{display:'none'}}/>
    {host?createPortal(children,host):null}
  </>;
}
