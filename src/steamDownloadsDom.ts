import { registerTelemetrySource } from './core/frontendTelemetry';
export const GLOBAL_NAME='gamedeck-steam-downloads-global';
export const ROUTE_SLOT_ID='gamedeck-steam-downloads-slot';

export type BridgeStatus={
  mounted:boolean;
  steamDocument:boolean;
  pageDetected:boolean;
  nativeSteamDownload:boolean;
  nativeMarkers:number;
  queueSections:number;
  placement:'none'|'embedded'|'fallback'|'route';
  lastError:string;
  lastSeen:number;
  href:string;
  routeGate:'off'|'learning'|'on';
  scans:number;
  skipped:number;
  lastScanMs:number;
};
export const bridgeStatus:BridgeStatus={
  mounted:false,steamDocument:false,pageDetected:false,nativeSteamDownload:false,
  nativeMarkers:0,queueSections:0,placement:'none',lastError:'',lastSeen:0,
  href:'',routeGate:'learning',scans:0,skipped:0,lastScanMs:0,
};
/** The in-route frame (steamDownloadsRoute.tsx) owns the panel while mounted. */
export const routeFrameState={mounted:0,disabled:false};
const routeFrameListeners=new Set<()=>void>();
export function notifyRouteFrame(){for(const fn of Array.from(routeFrameListeners)){try{fn();}catch{}}}
export function subscribeRouteFrame(fn:()=>void){routeFrameListeners.add(fn);return()=>{routeFrameListeners.delete(fn);};}
export function routeFrameOwnsPanel(){return routeFrameState.mounted>0&&!routeFrameState.disabled;}
export function getSteamDownloadsBridgeStatus(){return {...bridgeStatus,routeFrame:routeFrameState.mounted,routeFrameDisabled:routeFrameState.disabled};}
registerTelemetrySource('steam_downloads_bridge',getSteamDownloadsBridgeStatus);

export { normText, detectDownloadsPage, detectDownloadsPageWithRoute } from './steamDownloadsDetect';

function sectionContainer(doc:Document,label:HTMLElement|null):HTMLElement|null{
  if(!label)return null;
  const vw=Math.max(1,doc.defaultView?.innerWidth||1920);
  let cur:HTMLElement|null=label;
  let candidate:HTMLElement|null=null;
  for(let i=0;i<9&&cur;i++,cur=cur.parentElement){
    const r=cur.getBoundingClientRect();
    if(r.width>vw*.58&&r.height>=34&&r.height<=480)candidate=cur;
    if(r.width>vw*.90&&r.height>60)break;
  }
  return candidate||label.parentElement;
}

export function ensurePortalHost(doc:Document):HTMLDivElement{
  const old=doc.getElementById(ROUTE_SLOT_ID) as HTMLDivElement|null;
  if(old)return old;
  const host=doc.createElement('div');
  host.id=ROUTE_SLOT_ID;
  host.dataset.gamedeck='downloads';
  return host;
}

export function placePortalHost(doc:Document,host:HTMLDivElement,found:(HTMLElement|null)[]):'embedded'|'fallback'{
  const label=found[2]||found[1]||found[0]||null;
  const anchor=sectionContainer(doc,label);
  if(anchor?.parentElement){
    const parent=anchor.parentElement;
    if(label){
      const box=parent.getBoundingClientRect(),text=label.getBoundingClientRect();
      const rtl=doc.defaultView?.getComputedStyle(label).direction==='rtl';
      const inset=Math.round(Math.min(96,Math.max(0,rtl?box.right-text.right:text.left-box.left))*10)/10+'px';
      if(host.style.getPropertyValue('--gd-downloads-native-inset')!==inset)host.style.setProperty('--gd-downloads-native-inset',inset);
    }
    if(parent.lastElementChild!==host)parent.appendChild(host);
    host.classList.remove('gd-downloads-fallback-host');
    host.classList.add('gd-downloads-embedded-host');
    return 'embedded';
  }
  // Page was positively detected but its exact hierarchy changed.
  // Attach only inside the Steam UI document, never the plugin realm's document.
  const target=doc.getElementById('root')||doc.body;
  if(host.parentElement!==target)target.appendChild(host);
  host.classList.remove('gd-downloads-embedded-host');
  host.classList.add('gd-downloads-fallback-host');
  return 'fallback';
}
