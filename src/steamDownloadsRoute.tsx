import { isValidElement, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { routerHook } from '@decky/api';
import { DownloadsRouteLayout } from './steamDownloadsLayout';
import { bridgeStatus, routeFrameState, notifyRouteFrame } from './steamDownloadsDom';
import { sanitizeFrontendError } from './core/frontendError';
import { traceUi } from './core/uiTrace';

export const DOWNLOADS_ROUTE='/downloads';
export const DOWNLOADS_ROUTE_CURRENT='/routes/library/downloads';
export const DOWNLOADS_ROUTE_LIBRARY='/library/downloads';
/** Below this height the wrapped Steam page is considered collapsed by our frame. */
const MIN_PAGE_HEIGHT=40;
const HEALTH_CHECK_MS=1500;

/**
 * GameDeck transfers rendered INSIDE Steam's /downloads route tree.
 *
 * Put Steam and GameDeck in the same navigation tree and keep both visual and
 * controller order native-first. Steam retains its own scroller and entry focus.
 *
 * Safety: if the wrapped page collapses (unknown Steam layout), the frame steps aside
 * for the session and the proven global-portal placement takes over again.
 */
export function DownloadsRouteFrame({children}:{children:any}){
  const [inline,setInline]=useState(()=>!routeFrameState.disabled);
  const pageRef=useRef<HTMLDivElement|null>(null);
  useLayoutEffect(()=>{
    if(!inline)return;
    routeFrameState.mounted++;bridgeStatus.placement='route';notifyRouteFrame();traceUi('Téléchargements · placement','file Steam puis section du Catalogue');
    return()=>{routeFrameState.mounted=Math.max(0,routeFrameState.mounted-1);if(bridgeStatus.placement==='route')bridgeStatus.placement='none';notifyRouteFrame();};
  },[inline]);
  useEffect(()=>{
    if(!inline)return;
    const timer=setTimeout(()=>{
      let height=0;
      try{height=pageRef.current?.getBoundingClientRect().height||0;}catch{}
      if(pageRef.current&&height<MIN_PAGE_HEIGHT){
        routeFrameState.disabled=true;
        bridgeStatus.lastError=`route frame disabled: Steam page height ${Math.round(height)}px`;
        console.warn('[GameDeck] Downloads route frame collapsed the Steam page; using the portal fallback');
        traceUi('Téléchargements · placement',`cadre de route désactivé (page Steam ${Math.round(height)}px) → repli portail`);
        setInline(false);
      }
    },HEALTH_CHECK_MS);
    return()=>clearTimeout(timer);
  },[inline]);
  if(!inline)return children;
  return <DownloadsRouteLayout pageRef={pageRef}>{children}</DownloadsRouteLayout>;
}

/** Wrap a route's element once; anything unexpected is returned untouched. */
export function wrapDownloadsRoute(props:any){
  try{
    const child=props?.children;
    if(!isValidElement(child))return props;
    if((child as any).type===DownloadsRouteFrame)return props;
    return {...props,children:<DownloadsRouteFrame>{child}</DownloadsRouteFrame>};
  }catch(e){
    bridgeStatus.lastError=sanitizeFrontendError(e);
    return props;
  }
}

export function applySteamDownloadsRoutePatch():{remove:()=>void}{
  let token:any=null,currentToken:any=null,libraryToken:any=null;
  try{libraryToken=routerHook.addPatch(DOWNLOADS_ROUTE_LIBRARY,wrapDownloadsRoute as any);}
  catch(e){const safe=sanitizeFrontendError(e);bridgeStatus.lastError=safe;console.warn('[GameDeck] Library Downloads route patch failed',safe);}
  try{currentToken=routerHook.addPatch(DOWNLOADS_ROUTE_CURRENT,wrapDownloadsRoute as any);}
  catch(e){const safe=sanitizeFrontendError(e);bridgeStatus.lastError=safe;console.warn('[GameDeck] Current Downloads route patch failed',safe);}
  try{token=routerHook.addPatch(DOWNLOADS_ROUTE,wrapDownloadsRoute as any);}
  catch(e){const safe=sanitizeFrontendError(e);bridgeStatus.lastError=safe;console.warn('[GameDeck] Legacy Downloads route patch failed',safe);}
  return{remove:()=>{
    try{if(libraryToken)routerHook.removePatch(DOWNLOADS_ROUTE_LIBRARY,libraryToken);}catch{}
    try{if(currentToken)routerHook.removePatch(DOWNLOADS_ROUTE_CURRENT,currentToken);}catch{}
    try{if(token)routerHook.removePatch(DOWNLOADS_ROUTE,token);}catch{}
  }};
}
