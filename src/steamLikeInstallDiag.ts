import { call } from './steamLikeShared';

function rectOf(el: HTMLElement | null) {
  if (!el) return null;
  const b = el.getBoundingClientRect(); const cs = getComputedStyle(el);
  return {x:Math.round(b.x),y:Math.round(b.y),w:Math.round(b.width),h:Math.round(b.height),pos:cs.position,tf:cs.transform==='none'?'':cs.transform,w0:cs.width};
}

/**
 * Read-only geometry probe for the install modal.
 *
 * GameDeck no longer mutates the modal geometry at runtime.  The panel is sized in CSS
 * (.gd-install-modal) and centred by Decky's own modal overlay — exactly like every other
 * GameDeck dialog (drive picker, saves, source details), which all centre correctly under
 * Gaming Mode.  Earlier releases scaled+translated the inert .gd-install-layout child to
 * "compensate" the transformed Decky modal host; that arithmetic mixed rendered
 * (getBoundingClientRect) and layout (offsetWidth / window.innerWidth) coordinate spaces,
 * so it resized the panel off itself and shifted it off-centre instead of centring it.
 *
 * This probe only *records* the real geometry into the exportable client log, so an
 * off-centring can still be diagnosed from a user's diagnostic bundle without any DOM
 * mutation.
 */
export function logInstallLayout(tag:string):void{
  try{
    const modal=document.querySelector('.gd-install-modal') as HTMLElement|null;
    const layout=document.querySelector('.gd-install-layout') as HTMLElement|null;
    const payload={tag,vw:window.innerWidth,vh:window.innerHeight,modal:rectOf(modal),layout:rectOf(layout),parents:transformedParents(modal)};
    void call('log_client','install-layout '+JSON.stringify(payload));
  }catch(e){void call('log_client','install-layout capture-error: '+String(e));}
}

function transformedParents(el:HTMLElement|null){
  const out:any[]=[]; let p=el?.parentElement||null, depth=0;
  while(p&&depth++<8){const cs=getComputedStyle(p);if(cs.transform!=='none'||cs.position==='fixed')out.push({tag:p.tagName,cls:String(p.className||'').slice(0,120),rect:rectOf(p),tf:cs.transform});p=p.parentElement;}
  return out;
}

/** Defer diagnostic RPC until the focus graph has settled. The probe is intentionally
 * read-only and must never compete with the source -> Continue -> Install transition. */
export function scheduleInstallLayoutLog(tag:string):()=>void{
  const w=window as any;
  // Geometry telemetry is opt-in now that the TV layout is stable. Avoid any timer/RPC
  // during normal controller transitions; enable only for an explicit diagnostic run.
  if(!w.__GAMEDECK_DEBUG_INSTALL_LAYOUT__)return()=>{};
  let cancelled=false;
  const run=()=>{if(!cancelled)logInstallLayout(tag);};
  if(typeof w.requestIdleCallback==='function'){
    const id=w.requestIdleCallback(run,{timeout:750}); return()=>{cancelled=true;w.cancelIdleCallback?.(id);};
  }
  const id=window.setTimeout(run,300); return()=>{cancelled=true;window.clearTimeout(id);};
}
