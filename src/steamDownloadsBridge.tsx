import { useRef } from 'react';
import { createPortal } from 'react-dom';
import { routerHook } from '@decky/api';
import { GameDeckDownloadsPanel } from './steamDownloadsPanel';
import { guarded } from './components/errorBoundary';
import { GLOBAL_NAME, ROUTE_SLOT_ID, bridgeStatus } from './steamDownloadsDom';
import { useSteamDownloadsPortal } from './steamDownloadsWatcher';
import { applySteamDownloadsRoutePatch } from './steamDownloadsRoute';
import { sanitizeFrontendError } from './core/frontendError';
import { tr } from './core/i18n';

type Handle={remove:()=>void};

function GameDeckDownloadsGlobalBridge(){
  const realmRef=useRef<HTMLDivElement|null>(null);
  const {host,active,placement}=useSteamDownloadsPortal(realmRef);
  // This marker is rendered by Decky's global wrapper: ownerDocument is the real Steam UI realm.
  return <>
    <div ref={realmRef} data-gamedeck-steam-realm="1" style={{position:'fixed',width:1,height:1,left:-10000,top:-10000,pointerEvents:'none',opacity:0}}/>
    {host&&active&&createPortal(<><style>{PORTAL_HOST_CSS}</style>{guarded(tr('Téléchargements','Downloads'),<GameDeckDownloadsPanel placement={placement}/>)}</>,host)}
  </>;
}

const PORTAL_HOST_CSS=`
#${ROUTE_SLOT_ID}.gd-downloads-embedded-host{display:block;width:100%;box-sizing:border-box}
#${ROUTE_SLOT_ID}.gd-downloads-fallback-host{display:block;width:calc(100% - 6vw);margin:14px 3vw;box-sizing:border-box}
#${ROUTE_SLOT_ID}.gd-downloads-fallback-host .gamedeck-steam-downloads{background:var(--gamedeck-surface,color-mix(in srgb,currentColor 7%,transparent))}
`;

export function applySteamDownloadsPatch():Handle{
  // Primary placement inside the /downloads route (same navigation tree as
  // Steam's page); the global portal below remains the automatic fallback.
  const route=applySteamDownloadsRoutePatch();
  try{routerHook.removeGlobalComponent(GLOBAL_NAME);}catch{}
  try{routerHook.addGlobalComponent(GLOBAL_NAME,GameDeckDownloadsGlobalBridge);console.info('[GameDeck] Steam Downloads global component registered');}
  catch(e:any){const safe=sanitizeFrontendError(e);bridgeStatus.lastError=safe;console.warn('[GameDeck] Steam Downloads global registration failed',safe);}
  return{remove:()=>{
    route.remove();
    try{routerHook.removeGlobalComponent(GLOBAL_NAME);}catch{}
    // Portal cleanup runs in component unmount because it belongs to Steam's ownerDocument.
    bridgeStatus.mounted=false;bridgeStatus.pageDetected=false;bridgeStatus.nativeSteamDownload=false;
    bridgeStatus.nativeMarkers=0;bridgeStatus.queueSections=0;bridgeStatus.placement='none';
  }};
}
