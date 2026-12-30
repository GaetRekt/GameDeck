export type LibraryReturnSnapshot={
  appid:number;scrollTop:number;scrollLeft:number;pointX:number;pointY:number;
  scrollRect:[number,number,number,number];ts:number;
};

const APP_SELECTOR='[data-appid],[data-app-id],[data-app-id-value]';
const FOCUS_SELECTOR='.Focusable,[tabindex],a[href*="/library/app/"]';

export function isNonSteamAppId(id:number){return (Number(id)>>>0)>=0x80000000;}
export function routeAppId(path:string){const m=String(path||'').match(/\/(?:routes\/)?library\/app\/(\d+)/i);return m?(Number(m[1])>>>0):0;}
export function isLibrarySurface(path:string){
  const p=String(path||'').toLowerCase();
  return /\/(?:routes\/)?library(?:\/|$)/.test(p)&&!p.includes('/library/app/')&&!p.includes('/library/downloads');
}
export function uiRoute(doc:Document){
  try{const p=String(globalThis.window?.location?.pathname||'');if(p.includes('/routes/')||p.startsWith('/library/'))return p;}catch{}
  try{return String(doc.defaultView?.location?.pathname||'');}catch{return '';}
}
/** The app a library tile shows, read from Steam's own component: its tiles carry no AppID in the DOM. A position
 * on screen is no identity — Steam rebuilds the grid at its top on return, and the tile found where the opened one
 * had been was another game. */
export function componentAppId(el:HTMLElement|null):number{
  try{
    const key=el?Object.keys(el).find(k=>k.startsWith('__reactFiber')):'';
    for(let f:any=key?(el as any)[key]:null,i=0;f&&i<40;f=f.return,i++){
      const p=f.memoizedProps||{},app=p.app||p.overview||p.appOverview,id=Number(app?.appid||p.appid||p.appId||0);
      if(id>0)return id>>>0;
    }
  }catch{}
  return 0;
}
export function elementAppId(el:HTMLElement|null):number{
  for(let cur=el;cur;cur=cur.parentElement){
    const raw=cur.dataset?.appid||cur.getAttribute?.('data-app-id')||cur.getAttribute?.('data-app-id-value')||'';
    const n=Number(raw);if(n>0)return n>>>0;
    const href=(cur as HTMLAnchorElement).href||cur.getAttribute?.('href')||'';const routed=routeAppId(href);if(routed)return routed;
  }
  return componentAppId(el);
}
export function scrollParent(el:HTMLElement|null):HTMLElement|null{
  for(let p=el?.parentElement||null;p;p=p.parentElement){
    try{if(p.scrollHeight>p.clientHeight+80){const s=p.ownerDocument.defaultView?.getComputedStyle(p);if(!s||/(auto|scroll)/.test(`${s.overflowY} ${s.overflow}`))return p;}}catch{}
  }
  return null;
}
function cardFromTarget(target:HTMLElement|null){
  if(!target)return null;
  return target.closest<HTMLElement>(`${APP_SELECTOR},a[href*="/library/app/"],${FOCUS_SELECTOR}`)||null;
}
export function captureLibraryReturn(target:HTMLElement|null):LibraryReturnSnapshot|null{
  const card=cardFromTarget(target);if(!card)return null;
  const sc=scrollParent(card);if(!sc)return null;
  let r:DOMRect,sr:DOMRect;try{r=card.getBoundingClientRect();sr=sc.getBoundingClientRect();}catch{return null;}
  return {appid:elementAppId(card),scrollTop:Number(sc.scrollTop||0),scrollLeft:Number(sc.scrollLeft||0),pointX:r.left+r.width/2,pointY:r.top+r.height/2,scrollRect:[sr.left,sr.top,sr.width,sr.height],ts:Date.now()};
}
function directTile(doc:Document,id:number){
  if(!id)return null;
  for(const el of Array.from(doc.querySelectorAll<HTMLElement>(`${APP_SELECTOR},a[href*="/library/app/"]`)))if(elementAppId(el)===id)return el;
  for(const el of Array.from(doc.querySelectorAll<HTMLElement>(FOCUS_SELECTOR)))if(componentAppId(el)===id)return el;
  return null;
}
/** Whether the tiles on screen say which app they show: then only the exact one is the one to come back to. */
function tilesHaveIdentity(doc:Document){
  return Array.from(doc.querySelectorAll<HTMLElement>(FOCUS_SELECTOR)).slice(0,60).some(el=>componentAppId(el)>0);
}
function findScroller(doc:Document,x:LibraryReturnSnapshot){
  const tile=directTile(doc,x.appid);const direct=scrollParent(tile);if(direct)return direct;
  const [l,t,w,h]=x.scrollRect;let best:HTMLElement|null=null,score=Infinity;
  for(const el of Array.from(doc.querySelectorAll<HTMLElement>('div,main,section'))){
    if(el.scrollHeight<=el.clientHeight+80)continue;
    let r:DOMRect;try{r=el.getBoundingClientRect();}catch{continue;}
    const s=Math.abs(r.left-l)+Math.abs(r.top-t)+Math.abs(r.width-w)*.25+Math.abs(r.height-h)*.25;
    if(s<score){score=s;best=el;}
  }
  return best;
}
export function restoreLibraryReturn(doc:Document,x:LibraryReturnSnapshot,scrollDone:boolean){
  const sc=findScroller(doc,x);if(!sc)return {done:false,scrolled:scrollDone};
  if(!scrollDone){sc.scrollTop=x.scrollTop;sc.scrollLeft=x.scrollLeft;return {done:false,scrolled:true,scroller:sc};}
  let tile=directTile(doc,x.appid);
  if(!tile&&tilesHaveIdentity(doc)){
    // The opened tile is not drawn (the grid only draws what is near): put the grid back where it was and look again.
    if(Math.abs(sc.scrollTop-x.scrollTop)>2){sc.scrollTop=x.scrollTop;sc.scrollLeft=x.scrollLeft;}
    return {done:false,scrolled:true,scroller:sc};
  }
  if(!tile){
    try{const hit=doc.elementFromPoint(x.pointX,x.pointY) as HTMLElement|null;tile=(hit?.closest?.(FOCUS_SELECTOR) as HTMLElement|null)||null;}catch{}
  }
  if(!tile)return {done:false,scrolled:scrollDone};
  try{const r=tile.getBoundingClientRect(),sr=sc.getBoundingClientRect();if(r.bottom<sr.top||r.top>sr.bottom)tile.scrollIntoView({block:'nearest',inline:'nearest'});}catch{}
  return {done:true,scrolled:scrollDone,tile,scroller:sc};
}
