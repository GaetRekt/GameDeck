import { useLayoutEffect, useState } from 'react';
import { bridgeStatus, normText, detectDownloadsPageWithRoute, ensurePortalHost, placePortalHost, routeFrameOwnsPanel, subscribeRouteFrame } from './steamDownloadsDom';
import { sanitizeFrontendError } from './core/frontendError';
import { registerWorker } from './core/backgroundWorkers';
import { outsideGames } from './core/gameActivity';
import { downloadsGateAllowsSkip } from './steamDownloadsGate';

export function useSteamDownloadsPortal(realmRef:{current:HTMLDivElement|null}){
  const [host,setHost]=useState<HTMLDivElement|null>(null);
  const [active,setActive]=useState(false);
  const [placement,setPlacement]=useState<'embedded'|'fallback'>('embedded');

  useLayoutEffect(()=>{
    const realmNode=realmRef.current;
    const doc=realmNode?.ownerDocument||null;
    bridgeStatus.mounted=true;
    bridgeStatus.steamDocument=!!doc;
    bridgeStatus.lastSeen=Date.now();
    if(!doc){
      bridgeStatus.lastError='Impossible de résoudre le document Steam depuis le composant global';
      console.warn('[GameDeck] Steam document unavailable from global component');
      return()=>{bridgeStatus.mounted=false;bridgeStatus.steamDocument=false;};
    }

    const node=ensurePortalHost(doc);
    let alive=true,timer:any,debounceTimer:any=null,pending=false,lastPositive=0;
    const transitionGraceMs=2200;  // the same grace as the gate's rule (steamDownloadsGate.ts)
    let firstHref='',lastFullScan=0;const mountedAt=Date.now();
    // The rule is in steamDownloadsGate.ts; the status object keeps the gate, as the diagnostic reads it there.
    const gateAllowsSkip=(href:string,now:number)=>{
      const state={routeGate:bridgeStatus.routeGate,firstHref,lastFullScan,lastPositive,mountedAt};
      const skip=downloadsGateAllowsSkip(state,href,now);firstHref=state.firstHref;bridgeStatus.routeGate=state.routeGate;
      return skip;
    };

    const worker=registerWorker('downloads-bridge','front','places the Catalog block in the Downloads page of Steam');
    const evaluate=()=>{
      if(!alive)return;
      if(worker.held(doc)){bridgeStatus.skipped++;return true;}  // Nothing to show under a running game
      try{
        const now=Date.now();
        const docHref=normText(doc.defaultView?.location?.href||'');
        const uiRoute=normText(typeof window!=='undefined'?(window.location?.pathname||window.location?.href||''):'');
        const href=uiRoute||docHref;
        bridgeStatus.href=href;
        // The in-route frame renders the panel inside Steam's own navigation
        // tree; the portal steps aside so the panel never appears twice.
        if(routeFrameOwnsPanel()){
          if(node.isConnected)node.remove();
          bridgeStatus.pageDetected=true;bridgeStatus.placement='route';setActive(false);return;
        }
        if(doc.visibilityState==='hidden'||gateAllowsSkip(href,now)){
          bridgeStatus.skipped++;worker.waited();  // not Steam's Downloads page: a look at the route, no scan
          if(!(lastPositive&&now-lastPositive<transitionGraceMs)&&node.isConnected){
            node.remove(); bridgeStatus.placement='none'; bridgeStatus.pageDetected=false; setActive(false);
          }
          return;
        }
        lastFullScan=now;worker.ran();
        const t0=(doc.defaultView?.performance||performance).now();
        const page=detectDownloadsPageWithRoute(doc,uiRoute);
        bridgeStatus.scans++;
        bridgeStatus.lastScanMs=Math.round(((doc.defaultView?.performance||performance).now()-t0)*10)/10;
        if(page.active&&!page.href.includes('download')&&page.href.includes('/routes/'))bridgeStatus.routeGate='off';
        bridgeStatus.pageDetected=page.active;
        bridgeStatus.nativeSteamDownload=page.nativeActive;
        bridgeStatus.nativeMarkers=page.nativeMarkers;
        bridgeStatus.queueSections=page.count;
        bridgeStatus.lastSeen=now;
        bridgeStatus.lastError='';
        if(page.active)lastPositive=now;
        if(!page.active){
          if(lastPositive&&now-lastPositive<transitionGraceMs&&href.includes('download'))return;
          const active=doc.activeElement as HTMLElement|null;
          if(active&&node.contains(active)){try{active.blur();}catch{}}
          if(node.isConnected)node.remove();
          bridgeStatus.placement='none'; setActive(false); return;
        }
        const mode=placePortalHost(doc,node,page.found);
        bridgeStatus.placement=mode; setPlacement(mode); setActive(true);
      }catch(e:any){
        const safe=sanitizeFrontendError(e);
        bridgeStatus.lastError=safe;
        console.warn('[GameDeck] downloads page watcher',safe);
      }
    };

    let lastEval=0;
    const win=doc.defaultView||window;
    const schedule=()=>{
      if(pending)return;
      pending=true;
      const wait=Math.max(0,250-(Date.now()-lastEval));
      debounceTimer=win.setTimeout(()=>{debounceTimer=null;pending=false;lastEval=Date.now();evaluate();},wait);
    };
    const target=doc.getElementById('root')||doc.documentElement||doc.body;
    const Obs=(doc.defaultView as any)?.MutationObserver||MutationObserver;
    const obs=new Obs(schedule);
    // Adaptive safety pass (1 s, 5 s under a running game) instead of a fixed 1 Hz interval.
    const tick=()=>{if(!alive)return;const under=evaluate()===true;timer=win.setTimeout(tick,under?5000:1000);};
    // childList only: class/style/focus churn must never trigger a scan per frame.
    // Observer and safety pass are off during a game (outsideGames); one pass when it ends.
    const offGame=outsideGames(()=>{obs.observe(target,{childList:true,subtree:true});timer=win.setTimeout(tick,1000);return()=>{obs.disconnect();win.clearTimeout(timer);};},schedule);
    const unsubscribeFrame=subscribeRouteFrame(schedule);
    evaluate(); setHost(node);
    console.info('[GameDeck] Steam Downloads watcher mounted in Steam ownerDocument');

    return()=>{
      alive=false; worker.stop(); unsubscribeFrame(); offGame(); win.clearTimeout(timer);win.clearTimeout(debounceTimer);debounceTimer=null;pending=false;obs.disconnect();
      if(node.isConnected)node.remove(); setHost(null);
      bridgeStatus.mounted=false; bridgeStatus.pageDetected=false; bridgeStatus.nativeSteamDownload=false;
      bridgeStatus.nativeMarkers=0; bridgeStatus.queueSections=0; bridgeStatus.placement='none';
      console.info('[GameDeck] Steam Downloads watcher unmounted');
    };
  },[]);

  return {host,active,placement};
}
