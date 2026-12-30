import {useEffect,useRef,type RefObject} from 'react';
import {bindQamHeaderClip} from './qamHeaderClip';
import {steamWindowInFront} from './steamWindowFront';

/** Reveal only within our own scrollport, without changing Steam's focus or route. */
export function useBoundedScreenVisibility(ref:RefObject<HTMLElement>,enabled:boolean,qam=false){
  useEffect(()=>qam?bindQamHeaderClip(ref.current):undefined,[qam]);
  const pending=useRef<{view:Window;timer:number;node:HTMLElement}|null>(null);
  const cancel=()=>{if(pending.current){pending.current.view.clearTimeout(pending.current.timer);pending.current=null;}};
  const schedule=(node:HTMLElement)=>{
    const root=ref.current,view=root?.ownerDocument.defaultView;
    if(!enabled||!root||!view||!node||!root.contains(node)||node.closest('[role="dialog"]'))return;
    if(pending.current?.node===node)return;
    cancel();const timer=view.setTimeout(()=>{
      pending.current=null;
      if(!root.isConnected||ref.current!==root||!root.contains(node)||!steamWindowInFront(root.ownerDocument)||
        !(node===root.ownerDocument.activeElement||node.matches('.gpfocus')))return;
      if(Array.from(root.ownerDocument.querySelectorAll('[role="dialog"]')).some(el=>el.getBoundingClientRect().width>0))return;
      const area=root.getBoundingClientRect(),box=node.getBoundingClientRect(),style=view.getComputedStyle(root);
      const top=Math.max(0,area.top)+Math.max(20,(parseFloat(style.paddingTop)||0)+6),bottom=Math.min(view.innerHeight,area.bottom)-Math.max(64,parseFloat(style.paddingBottom)||0);
      const delta=box.bottom>bottom?box.bottom-bottom:box.top<top?box.top-top:0;
      if(delta)root.scrollTop=Math.max(0,Math.min(root.scrollHeight-root.clientHeight,root.scrollTop+delta));
      node.dataset.gdScreenReveal=JSON.stringify({status:delta?'adjusted':'visible',after:Math.round(node.getBoundingClientRect().bottom),safe:Math.round(bottom)});
    },250);
    pending.current={view,timer,node};
  };
  useEffect(()=>{
    const root=ref.current,view=root?.ownerDocument.defaultView;
    const Observer=(view as (Window&typeof globalThis)|null)?.ResizeObserver;
    if(!enabled||!root||!Observer)return cancel;
    const observer=new Observer(()=>{
      const node=root.ownerDocument.activeElement;
      if(node&&root.contains(node))schedule(node as HTMLElement);
    });
    // Rows, warnings and late probe results resize their section, not the scrollport.
    for(const child of Array.from(root.children))observer.observe(child);
    return()=>{observer.disconnect();cancel();};
  },[enabled]);
  return {onFocusCapture:(event:any)=>schedule(event.target as HTMLElement),
    onBlurCapture:(event:any)=>{if(pending.current?.node===event.target)cancel();}};
}
