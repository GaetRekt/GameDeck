import { nativeCompanionPlacement } from './steamCatalogNativePlacement';
import { createPortal } from 'react-dom';
import { useLayoutEffect, useRef, useState, type ReactNode } from 'react';
import { DIR_LEFT, DIR_RIGHT } from './controllerLinearNav';
import { takeSteamFocus } from './core/steamFocus';
import { traceUi } from './core/uiTrace';
import { registerWorker } from './core/backgroundWorkers';
import { afterGame } from './core/gameActivity';
import { findRenderedNativePrimary } from './steamCatalogNativeDom';
import { registerTelemetrySource } from './core/frontendTelemetry';
import { onCapture, take } from './core/inputBus';
import { actionSkippedOnLeft, rightOnSameRow } from './core/companionRowNav';
import { COMPANION_PLACED } from './steamCatalogNativeHeading';

export const nativePlayCompanionStatus={active:0,appId:0,hostFound:false,handoffs:0,lastError:'',placement:'pending'};
registerTelemetrySource('steam_play_companion',()=>({...nativePlayCompanionStatus}));

const stop=(evt:any,into?:HTMLElement|null)=>take(evt,'steamCatalogNativeCompanion',into);
function sameStop(a:HTMLElement|null,b:HTMLElement|null):boolean{
  if(!a||!b)return false;
  return a===b||a.contains(b)||b.contains(a);
}

/**
 * Render one GameDeck primary action immediately beside Steam's real native Play button.
 *
 * This is deliberately a DOM portal, not a React-tree replacement: Steam keeps ownership
 * of its Play subtree and navigation node.  The GameDeck action keeps the same React key
 * while it changes from « Mettre à jour » to Pause/Reprendre/Appliquer/Finaliser, so the
 * controller never loses the node it just activated.
 *
 * ← from the companion returns to Jouer and → from Jouer enters the companion.  Every
 * other direction is left to Steam / steamCatalogPageNav.
 */
export function NativePlayCompanionPortal({appId,children}:{appId:number;children:ReactNode}){
  const markerRef=useRef<HTMLSpanElement|null>(null);
  const [host,setHost]=useState<HTMLElement|null>(null);
  const canPortal=typeof document!=='undefined'&&typeof document.addEventListener==='function';
  useLayoutEffect(()=>{
    if(!canPortal)return;
    const marker=markerRef.current,doc=marker?.ownerDocument;if(!marker||!doc)return;
    nativePlayCompanionStatus.active++;nativePlayCompanionStatus.appId=appId;nativePlayCompanionStatus.lastError='';
    let portalHost:HTMLElement|null=null,playNode:HTMLElement|null=null,timer:any=0,alive=true,lastTrace='';
    const report=(message:string)=>{if(message===lastTrace)return;lastTrace=message;traceUi('fiche Steam · action à côté de Jouer',`app ${appId} · ${message}`);};
    const ensureHost=()=>{
      if(portalHost)return portalHost;
      const h=doc.createElement('div');h.dataset.gamedeckNativeCompanionHost='1';h.className='gd-native-play-companion-host';
      portalHost=h;setHost(h);return h;
    };
    const worker=registerWorker('play-companion','pause','keeps the Catalog action beside Play; under a game, one look when it ends');
    const scan=()=>{
      if(!alive)return;
      try{
        const play=playNode?.isConnected?playNode:findRenderedNativePrimary(marker);
        if(play)playNode=play;
        if(!play){nativePlayCompanionStatus.hostFound=false;report('Jouer rendu non trouvé · en attente');}
        else{
          const placement=nativeCompanionPlacement(play);
          const parent=placement?.parent||marker.parentElement,anchor=placement?.anchor||marker;
          if(parent){
            const h=ensureHost();
            if(h.parentElement!==parent||h.previousSibling!==anchor){parent.insertBefore(h,anchor.nextSibling);h.dispatchEvent(new (doc.defaultView?.Event||Event)(COMPANION_PLACED));}
            const mode=placement?'row':'fallback';h.dataset.gdCompanionPlacement=mode;
            const offset=String(Math.round((play.getBoundingClientRect().left-h.getBoundingClientRect().left)*10)/10)+'px';
            if(h.style.getPropertyValue('--gd-native-title-offset')!==offset)h.style.setProperty('--gd-native-title-offset',offset);
            nativePlayCompanionStatus.hostFound=!!placement;nativePlayCompanionStatus.placement=mode;
            report(placement?'action dans la rangée visible de Jouer':'action conservée dans la fiche du Catalogue');
          }else nativePlayCompanionStatus.hostFound=false;
        }
      }catch(e:any){nativePlayCompanionStatus.hostFound=false;nativePlayCompanionStatus.lastError=String(e?.message||e||'erreur compagnon');report(`erreur · ${nativePlayCompanionStatus.lastError}`);}
      // The game page can stay mounted under a running game. No look at all then — one when it ends.
      worker.ran();if(!(worker.inGame(doc)&&afterGame(`play-companion:${appId}`,scan)))timer=setTimeout(scan,1000);
    };
    let press=0;
    const onButton=(evt:any)=>{
      const b=Number(evt?.detail?.button??-1),target=evt?.target as HTMLElement|null,mine=++press;
      const h=portalHost,play=playNode?.isConnected?playNode:null;
      if(!h||!play||!target)return;
      const actions=Array.from(h.querySelectorAll<HTMLElement>('[data-gamedeck-native-companion-action="1"]')),last=actions[actions.length-1];
      if(b===DIR_LEFT&&last&&!h.contains(target)&&!sameStop(play,target)&&rightOnSameRow(target,last)){
        // Steam moves first; if it went over the GameDeck action straight to Play, the action takes the focus. Any other press cancels.
        doc.defaultView?.requestAnimationFrame(()=>{
          if(!alive||mine!==press)return;const landed=Array.from(doc.querySelectorAll<HTMLElement>('.gpfocus')).pop()||null;
          if(actionSkippedOnLeft(target,last,false,landed,(el)=>sameStop(play,el))&&takeSteamFocus(last,true)){nativePlayCompanionStatus.handoffs++;traceUi('fiche Steam · ← vers l’action GameDeck','focus pris après Steam');}
        });
        return;
      }
      if(b===DIR_RIGHT&&sameStop(play,target)&&actions[0]){
        const ok=takeSteamFocus(actions[0],true);traceUi('fiche Steam · Jouer → action GameDeck',ok?'focus pris':'refusé → navigation Steam');
        if(ok){nativePlayCompanionStatus.handoffs++;stop(evt,actions[0]);}return;
      }
      if(h.contains(target)&&(b===DIR_LEFT||b===DIR_RIGHT)){
        const index=actions.findIndex((action)=>sameStop(action,target));
        if(index>=0){
          const next=b===DIR_RIGHT?actions[index+1]:(index>0?actions[index-1]:play);
          if(next){
            const ok=takeSteamFocus(next,true);traceUi('fiche Steam · navigation actions GameDeck',ok?'focus pris':'refusé → navigation Steam');
            if(ok){nativePlayCompanionStatus.handoffs++;stop(evt);}return;
          }
        }
      }
    };
    const offButton=onCapture(doc,'vgp_onbuttondown',onButton,'steamCatalogNativeCompanion');scan();
    return()=>{
      alive=false;worker.stop();clearTimeout(timer);offButton();
      try{portalHost?.remove();}catch{}setHost(null);
      nativePlayCompanionStatus.active=Math.max(0,nativePlayCompanionStatus.active-1);if(!nativePlayCompanionStatus.active)nativePlayCompanionStatus.hostFound=false;
    };
  },[appId,canPortal]);
  // Structural/headless tests do not have Steam's document. Keep the action visible in
  // the React tree there so its behaviour can still be exercised without a fake portal.
  if(!canPortal)return <>{children}</>;
  return <>
    <span ref={markerRef} aria-hidden="true" data-gamedeck-native-companion-bridge="1" style={{display:'none'}}/>
    {host?createPortal(children,host):null}
  </>;
}
