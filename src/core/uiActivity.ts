/**
 * Recent user input, used to keep Steam asset writes away from active navigation.
 *
 * Plugin code runs in Decky's shared JS context; its global `document` never sees
 * the D-pad/stick/keyboard input of the Steam window. Listeners are attached to Steam's
 * own document(s) (see UiTraceRealm), including gamepad presses (`vgp_onbuttondown`).
 */
import { onCapture } from './inputBus';
let lastUiActivity=0;
const attached=new Map<Document,()=>void>();
const EVENTS=['keydown','pointerdown','wheel','focusin','vgp_onbuttondown'];
function mark(){lastUiActivity=Date.now();}
export function attachUiActivity(doc:Document|null|undefined):()=>void{
  if(!doc||attached.has(doc))return ()=>{};
  const off=onCapture(doc,EVENTS,mark,'uiActivity',{passive:true});attached.set(doc,off);
  return ()=>{attached.delete(doc);off();};
}
function bind(){if(!attached.size&&typeof document!=='undefined'){attachUiActivity(document);lastUiActivity=Date.now();}}
/** Lifecycle: detach from every Steam document on plugin dismount. */
export function stopUiActivityTracking(){for(const off of Array.from(attached.values()))off();attached.clear();lastUiActivity=0;}
export function uiRecentlyActive(idleMs=2500){bind();return Date.now()-lastUiActivity<Math.max(250,idleMs);}
