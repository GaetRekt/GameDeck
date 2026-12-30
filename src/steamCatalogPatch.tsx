import { routerHook } from '@decky/api';
import { afterPatch, createReactTreePatcher, findInReactTree, appDetailsClasses, appDetailsHeaderClasses } from '@decky/ui';
import { catalogByAppId, catalogByStoreAppId, isNonSteamShortcutAppId, rpc, shouldPatchCatalogShortcut } from './steamCatalogState';
import { CatalogPlay, ExistingShortcutOffer, NativeSteamOffer, UnavailableSteamOffer } from './steamCatalogPlay';
import { classOf, installAtNativePlay, nativePlayAnchor, nativePlayIndex } from './steamCatalogNativePlay';
import { GD_STEAM_CLASSES, steamClassOf } from './core/steamClassNames';
import { traceUi } from './core/uiTrace';
import { NativePlayPortalFallback } from './steamCatalogPlayPortal';
import { dismissCrashAssist, handleCrashAssist } from './steamCrashAssist'; import { sayLauncherEnd } from './core/launcherEndNotice';
import { onAppLifetime } from './core/gameActivity'; import { sayAchievements } from './core/achievementToast';

// One trace line per (app, placement) — where GameDeck sits among Steam's children.
let lastPlacement='';
function tracePlacement(appId:number,mode:string,children:any[]){
  const key=`${appId}:${mode}:${children.length}`;if(key===lastPlacement)return;lastPlacement=key;
  const names=children.map((x:any,i:number)=>`${i}:${String(x?.key||'')||(classOf(x).split(' ')[0]||'').slice(0,28)||(typeof x?.type==='string'?x.type:x?.type?.name||'?')}`).join(' ');
  traceUi('fiche Steam · placement GameDeck',`app ${appId} · ${mode} · enfants InnerContainer = ${names}`.slice(0,600));
}

function appIdFromTree(ret:any){
  const n=findInReactTree(ret,(x:any)=>x?.props?.children?.props?.overview!=null) as any;
  return Number(n?.props?.children?.props?.overview?.appid||0);
}
function detailsContainer(ret:any){
  const inner=steamClassOf(appDetailsClasses,'InnerContainer',GD_STEAM_CLASSES.innerContainer);if(!inner)return null;
  return findInReactTree(ret,(x:any)=>Array.isArray(x?.props?.children)&&typeof x?.props?.className==='string'&&x.props.className.includes(inner)) as any;
}
function insertionIndex(children:any[]){
  const play=nativePlayIndex(children);if(play>=0)return play+1;
  const top=steamClassOf(appDetailsHeaderClasses,'TopCapsule',GD_STEAM_CLASSES.topCapsule),header=typeof (appDetailsClasses as any)?.Header==='string'?(appDetailsClasses as any).Header:''; // no alias known for the new client: DFL's table only
  const head=children.findIndex((x:any)=>{const c=classOf(x);return (!!top&&c.includes(top))||(!!header&&c.includes(header));});
  return head>=0?head+1:-1;
}
function isGameDeckChild(x:any):boolean{const key=String(x?.key||'');return key.startsWith('gamedeck-catalog-play-')||key.startsWith('gamedeck-native-offer-')||key.startsWith('gamedeck-native-watch-')||key.startsWith('gamedeck-adopt-offer-');}
function removeGameDeckSiblings(children:any[]){for(let i=children.length-1;i>=0;i--)if(isGameDeckChild(children[i]))children.splice(i,1);}

type Handle = { remove: () => void };
export function applyCatalogAppDetailsPatch(): Handle {
  let alive=true;
  const marker={active:true};
  let token:any;
  const renderPatches=new Set<any>();
  const patchedRenderFns=new Set<any>();
  const patch=(routerTree:any)=>{
    if(!alive)return routerTree;
    const routeProps=findInReactTree(routerTree,(x:any)=>typeof x?.renderFunc==='function') as any;
    if(!routeProps||routeProps.renderFunc?.__gamedeckDetailsPatched===true||routeProps.renderFunc?.__gamedeckDetailsPatched?.active)return routerTree;
    const patcher=createReactTreePatcher(
      [(tree:any)=>alive?findInReactTree(tree,(x:any)=>x?.props?.children?.props?.overview!=null)?.props?.children:undefined],
      (_args:any[],ret:any)=>{
        if(!alive)return ret;
        try{
          const appId=appIdFromTree(ret);
          if(!(appId>0))return ret;
          const shortcut=isNonSteamShortcutAppId(appId);
          const managedShortcut=shortcut && shouldPatchCatalogShortcut(appId);
          const nativeOffer=!shortcut ? catalogByStoreAppId(appId) : null;
          const adoptableShortcut=shortcut && !managedShortcut;
          const unavailableNative=!shortcut&&!nativeOffer;
          if(!managedShortcut && !nativeOffer && !adoptableShortcut && !unavailableNative)return ret;

          const inner=detailsContainer(ret);
          if(!inner?.props||!Array.isArray(inner.props.children))return ret;
          const children=inner.props.children as any[];
          removeGameDeckSiblings(children);

          const g=managedShortcut?catalogByAppId(appId):nativeOffer;
          const prefix=managedShortcut?'gamedeck-catalog-play-':(nativeOffer?'gamedeck-native-offer-':unavailableNative?'gamedeck-native-watch-':'gamedeck-adopt-offer-');
          const key=`${prefix}${appId}`;
          const el=managedShortcut ? <CatalogPlay key={key} appId={appId} initial={g} nativePlayPreserved/> : nativeOffer ? <NativeSteamOffer key={key} appId={appId} initial={nativeOffer}/> : unavailableNative ? <UnavailableSteamOffer key={key} appId={appId}/> : <ExistingShortcutOffer key={key} appId={appId}/>;

          // Never replace or nest inside Steam's real Play/Jouer subtree.
          // Keep its GamepadNavigationTree geometry intact and render GameDeck as a
          // sibling immediately after it. Uninstalled managed games repurpose only
          // the rendered native button semantics in steamCatalogNativeDom.ts.
          if(nativePlayAnchor(children))tracePlacement(appId,'après le bloc Jouer natif (ancre React locale)',children);
          if(installAtNativePlay(children,el))return ret;

          // Never manufacture a second Installer/Jouer row. Steam can expose Play through an opaque React component: the rendered
          // Jouer subtree exists, but no PlaySection class is reachable from props.children.
          // Keep a hidden React bridge here and portal GameDeck immediately after the REAL
          // rendered Play section. This preserves Steam's Play subtree and restores the
          // controller contract: Jouer ↓ GameDeck ↓ next Steam control.
          const fallback=<NativePlayPortalFallback key={key} appId={appId}>{el}</NativePlayPortalFallback>;
          const idx=insertionIndex(children);
          const bridgeIdx=idx>=0?Math.min(idx,children.length):children.length;
          if(idx>=0)children.splice(bridgeIdx,0,fallback);
          else children.splice(children.length,0,fallback);
          tracePlacement(appId,`portail DOM après Jouer rendu · pont React index ${bridgeIdx}`,children);
        }catch(e){console.warn('[GameDeck] app details patch',e);}
        return ret;
      }
    );
    const renderPatch=afterPatch(routeProps,'renderFunc',(args:any[],ret:any)=>alive?patcher(args,ret):ret) as any;
    if(renderPatch?.unpatch)renderPatches.add(renderPatch);
    routeProps.renderFunc.__gamedeckDetailsPatched=marker;
    patchedRenderFns.add(routeProps.renderFunc);
    return routerTree;
  };
  try{token=routerHook.addPatch('/library/app/:appid',patch as any);}
  catch(e){console.error('[GameDeck] router patch failed',e);}
  return {remove:()=>{
    alive=false;marker.active=false;
    try{if(token)routerHook.removePatch('/library/app/:appid',token);}catch{}
    for(const fn of patchedRenderFns){try{delete fn.__gamedeckDetailsPatched;}catch{}}
    for(const p of renderPatches){try{p.unpatch?.();}catch{}}
    patchedRenderFns.clear();renderPatches.clear();
  }};
}

export function registerPlaytimeListener() {
  let alive = true;
  const off = onAppLifetime((id, running) => {
    if (!alive) return;
    if (running) dismissCrashAssist();   // a game starts: the window of an earlier stop does not stay over it
    void rpc('catalog_session_event')(id, running).then((r:any)=>{
      if (!alive || running) return;
      handleCrashAssist(id,r);sayLauncherEnd(id,r);
      // Playtime is committed now; wake only entry readers, not artwork/GSH caches.
      if (r?.ok && r.state === 'stopped' && Number(r.seconds) > 0)
        window.dispatchEvent(new CustomEvent('gamedeck-session-ended',{detail:{appId:id}}));
      void Promise.resolve().then(()=>sayAchievements(id,r)).catch(()=>{});   // What the session unlocked — last, and never in the way of the page's wake-up
    }).catch(()=>{});
  });
  return () => { alive = false; off(); };
}
