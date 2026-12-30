import { onCapture } from './inputBus';
/** Clip only our scrolling content below Decky's transparent pinned heading. */
export function bindQamHeaderClip(root:HTMLElement|null){
  const view=root?.ownerDocument.defaultView;
  if(!root||!view)return()=>{};
  let branch:HTMLElement|null=root,header:HTMLElement|null=null;
  for(let depth=0;branch?.parentElement&&depth<8&&!header;depth++,branch=branch.parentElement){
    for(const sibling of Array.from(branch.parentElement.children)){
      if(sibling===branch)break;
      if(sibling instanceof view.HTMLElement&&view.getComputedStyle(sibling).position==='sticky')header=sibling;
    }
    if(/auto|scroll/.test(view.getComputedStyle(branch.parentElement).overflowY))break;
  }
  if(!header)return()=>{};
  const previous=root.style.getPropertyValue('clip-path'),priority=root.style.getPropertyPriority('clip-path');
  let frame=0,closed=false;
  const measure=()=>{frame=0;if(closed||!root.isConnected||!header?.isConnected)return;
    const r=root.getBoundingClientRect(),h=header.getBoundingClientRect();
    const overlap=Math.min(r.right,h.right)>Math.max(r.left,h.left)&&h.height>0;
    const inset=overlap?Math.min(r.height,Math.max(0,h.bottom-r.top+2)):0;
    root.style.setProperty('clip-path',`inset(${inset}px 0px 0px)`);
  };
  const schedule=()=>{if(!frame&&!closed)frame=view.requestAnimationFrame(measure);};
  const Observer=(view as Window&typeof globalThis).ResizeObserver;
  const observer=Observer?new Observer(schedule):null;observer?.observe(root);observer?.observe(header);
  const offScroll=onCapture(view,'scroll',schedule,'qamHeaderClip');view.addEventListener('resize',schedule);measure();
  return()=>{closed=true;if(frame)view.cancelAnimationFrame(frame);observer?.disconnect();
    offScroll();view.removeEventListener('resize',schedule);
    if(previous)root.style.setProperty('clip-path',previous,priority);else root.style.removeProperty('clip-path');
  };
}
