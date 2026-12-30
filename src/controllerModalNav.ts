import { useEffect } from 'react';
import { takeSteamFocus, takeVerifiedSteamFocus } from './core/steamFocus';
import { steamWindowInFront } from './core/steamWindowFront';
import { DIR_LEFT, DIR_RIGHT, moveLinearRow } from './controllerLinearNav';
import { traceUi } from './core/uiTrace';
import { onCapture, take } from './core/inputBus';
export const DIR_UP=9, DIR_DOWN=10;
const FOCUSABLE='button,[role="button"],a[href],input,select,[tabindex]:not([tabindex="-1"])';
/** Vertical lists (release cards, methods) navigated in DOM order. */
export const NAV_LIST_ATTR='data-gamedeck-nav-list';
const NAV_LISTS=`[${NAV_LIST_ATTR}],.gd-release-list,.gd-method-list`;
function visible(el:HTMLElement):boolean{
  try{if((el as HTMLButtonElement).disabled||el.getAttribute('aria-disabled')==='true'||el.getAttribute('aria-hidden')==='true')return false;const r=el.getBoundingClientRect();if(r.width<6||r.height<6)return false;const s=el.ownerDocument.defaultView?.getComputedStyle(el);return !(s&&(s.display==='none'||s.visibility==='hidden'||Number(s.opacity||1)===0));}catch{return false;}
}
function topModal(root:HTMLElement):boolean{
  try{const own=root.closest('.ModalOverlayContent');const active=Array.from(root.ownerDocument.querySelectorAll<HTMLElement>('.ModalOverlayContent.active'));return !active.length||!!own&&active[active.length-1]===own;}catch{return true;}
}
function candidates(root:HTMLElement):HTMLElement[]{
  const out:HTMLElement[]=[];
  for(const el of Array.from(root.querySelectorAll<HTMLElement>(FOCUSABLE))){if(!visible(el))continue;let p=el.parentElement,nested=false;while(p&&p!==root){if(p.matches?.(FOCUSABLE)&&visible(p)){nested=true;break;}p=p.parentElement;}if(!nested)out.push(el);}
  return out;
}
const stop=(evt:any,into?:HTMLElement|null)=>take(evt,'controllerModalNav',into);
// The focused element *is* or *is inside* a control. A container holding the focus
// (Steam's DialogContent) contains every control and must not count as "on the first one".
function stopOf(target:HTMLElement|null,items:HTMLElement[]):HTMLElement|null{return items.find((el)=>!!target&&(el===target||el.contains(target)))||null;}
function reveal(el:HTMLElement){try{el.scrollIntoView({block:'nearest',inline:'nearest'});}catch{}}
function focusOn(el:HTMLElement):boolean{const ok=takeVerifiedSteamFocus(el);if(ok)reveal(el);return ok;}
/**
 * Geometric neighbour, used only as a *fallback* (Steam did not move) or to enter the
 * modal.  Candidates must overlap the origin on the orthogonal axis, so a press
 * never jumps diagonally, and an item hidden below a scroll container's edge competes at
 * its real position instead of losing to the footer drawn in front of it.
 */
export function directional(items:HTMLElement[],origin:HTMLElement,button:number):HTMLElement|null{
  const a=origin.getBoundingClientRect(),acx=(a.left+a.right)/2,acy=(a.top+a.bottom)/2;const horizontal=button===DIR_LEFT||button===DIR_RIGHT;const sign=(button===DIR_RIGHT||button===DIR_DOWN)?1:-1;let best:HTMLElement|null=null,bestScore=Infinity;
  for(const el of items){if(el===origin||el.contains(origin)||origin.contains(el))continue;const r=el.getBoundingClientRect(),cx=(r.left+r.right)/2,cy=(r.top+r.bottom)/2;const primary=horizontal?(cx-acx)*sign:(cy-acy)*sign;if(primary<=4)continue;const overlap=horizontal?Math.min(r.bottom,a.bottom)-Math.max(r.top,a.top):Math.min(r.right,a.right)-Math.max(r.left,a.left);if(overlap<=0)continue;const secondary=horizontal?Math.abs(cy-acy):Math.abs(cx-acx);const score=primary*4+secondary;if(score<bestScore){bestScore=score;best=el;}}
  return best;
}
/** Previous/next enabled item of an explicit vertical list, or null at its edge. */
export function listNeighbour(list:HTMLElement,current:HTMLElement,button:number):HTMLElement|null{
  const rows=candidates(list);const i=rows.findIndex((el)=>el===current||el.contains(current)||current.contains(el));
  if(i<0)return null;const j=button===DIR_DOWN?i+1:i-1;return j>=0&&j<rows.length?rows[j]:null;
}
function focusedIn(root:HTMLElement):HTMLElement|null{
  try{const gp=Array.from(root.querySelectorAll<HTMLElement>('.gpfocus'));if(gp.length)return gp[gp.length-1];}catch{}
  const active=root.ownerDocument.activeElement as HTMLElement|null;return active&&root.contains(active)?active:null;
}
let pendingFallback:any=null,pendingOwner:HTMLElement|null=null,fallbackEpoch=0;
function cancelFallback(){
  ++fallbackEpoch;
  if(pendingFallback){try{pendingOwner?.ownerDocument.defaultView?.cancelAnimationFrame(pendingFallback);}catch{}}
  pendingFallback=null;pendingOwner=null;
}
/** Steam navigates first. Explicit lists correct the final destination two frames
 * later, after Steam's focus markers paint; an unacknowledged hand-off must not
 * combine with native navigation into a second step. Action rows stay explicit. */
// Mounted GameDeck dialogs, innermost last: only the top one handles a press (Steam's
// overlay classes are not always exposed to plugin code).
const openRoots:HTMLElement[]=[];
function isTop(root:HTMLElement):boolean{const live=openRoots.filter((r)=>r.isConnected);return !live.length||live[live.length-1]===root;}
export function modalControllerButton(root:HTMLElement|null,evt:any):boolean{
  if(!root||!topModal(root)||!isTop(root))return false;const b=Number(evt?.detail?.button??-1);if(![DIR_UP,DIR_DOWN,DIR_LEFT,DIR_RIGHT].includes(b))return false;cancelFallback();const target=evt?.target as HTMLElement|null;const items=candidates(root);if(!items.length)return false;
  // A press that belongs to another dialog (Détails over the install modal) is never
  // handled by the dialog underneath, even when Steam's overlay classes are not exposed.
  if(target&&target!==root.ownerDocument.body&&!root.contains(target)&&target.closest?.('.gd-install-layout,.ModalOverlayContent,[role="dialog"]'))return false;
  const blocked=target?.closest<HTMLElement>(FOCUSABLE);
  const current=stopOf(target,items)||(blocked&&root.contains(blocked)&&((blocked as HTMLButtonElement).disabled||blocked.getAttribute('aria-disabled')==='true')?blocked:null);
  if(current){
    const row=current.closest<HTMLElement>('[data-gamedeck-linear-actions="1"]');if(row&&root.contains(row)&&(b===DIR_LEFT||b===DIR_RIGHT)&&moveLinearRow(row,current,b,evt))return true;
    const column=current.closest<HTMLElement>('[data-gd-preparation-column]');
    if(column?.hasAttribute?.('data-gd-preparation-column')&&root.contains(column)&&(b===DIR_UP||b===DIR_DOWN)){
      const next=directional(items.filter(el=>column.contains(el)),current,b)||directional(items,current,b)||current;
      scheduleFallback(root,current,b,next);return false;
    }
    const list=current.closest<HTMLElement>(NAV_LISTS);
    if(list&&root.contains(list)&&(b===DIR_UP||b===DIR_DOWN)){
      const next=listNeighbour(list,current,b);
      if(next){scheduleFallback(root,current,b,next);return false;} // Steam moves first; a queued but unpainted hand-off must not create a second step.
    }
    scheduleFallback(root,current,b);return false;
  }
  // Steam sometimes leaves focus on DialogContent itself when an injected modal opens.
  // First D-pad press must enter the visible GameDeck controls instead of doing nothing.
  const preferred=root.querySelector<HTMLElement>('[data-gamedeck-modal-default="1"]');const ordered=[preferred,...items].filter((x,i,a):x is HTMLElement=>!!x&&visible(x)&&a.indexOf(x)===i);const dest=(b===DIR_UP||b===DIR_LEFT)?ordered[ordered.length-1]:ordered[0];if(dest&&focusOn(dest)){stop(evt,dest);return true;}return false;
}
function scheduleFallback(root:HTMLElement,origin:HTMLElement,button:number,expected:HTMLElement|null=null){
  const win=root.ownerDocument.defaultView;if(!win)return;
  cancelFallback();const epoch=fallbackEpoch;pendingOwner=root;
  const raf=(fn:()=>void)=>{try{return win.requestAnimationFrame(fn);}catch{return win.setTimeout(fn,16);}};
  pendingFallback=raf(()=>{if(epoch!==fallbackEpoch)return;pendingFallback=raf(()=>{
    if(epoch!==fallbackEpoch)return;pendingFallback=null;pendingOwner=null;
    if(!root.isConnected||!origin.isConnected||!topModal(root)||!isTop(root)||!steamWindowInFront(root.ownerDocument))return;
    const now=focusedIn(root);
    if(expected){if(!expected.isConnected||now===expected||!!now&&expected.contains(now))return;}
    else if(now&&now!==origin&&!origin.contains(now))return;
    const dest=expected||directional(candidates(root),origin,button);if(!dest)return;
    const ok=expected?focusOn(dest):takeSteamFocus(dest,true)||focusOn(dest);if(ok)reveal(dest);
    traceUi(expected?'modale · liste après Steam':'modale · secours géométrique',ok?'focus pris':'refusé');
  });});
}
export function useModalControllerNavigation(ref:{current:HTMLElement|null}){
  useEffect(()=>{const root=ref.current,doc=root?.ownerDocument;if(!root||!doc)return;openRoots.push(root);const onButton=(e:any)=>{modalControllerButton(root,e);};const off=onCapture(doc,'vgp_onbuttondown',onButton,'controllerModalNav');return()=>{if(pendingOwner===root)cancelFallback();off();const i=openRoots.lastIndexOf(root);if(i>=0)openRoots.splice(i,1);};},[]);
}
/** Explicit hand-off (A on « Choisis une méthode ↑ »): focus the first item of a list. */
export function focusFirstIn(root:HTMLElement|null,selector:string):boolean{
  const el=root?.querySelector<HTMLElement>(selector);return !!el&&focusOn(el);
}
