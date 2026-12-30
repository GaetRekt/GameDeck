import { useEffect, useRef } from 'react';
import { steamWindowInFront } from './steamWindowFront';

/** Steam can scroll an overflow:hidden BasicUI ancestor after DOM focus. */
export function revealManagedLibraryCard(node:HTMLElement,context?:HTMLElement|null,fromTop=false){
  const view=node.ownerDocument.defaultView;if(!view)return {status:'no-window'};
  let scroller:HTMLElement|null=node.parentElement;
  for(let n=0;scroller&&n<40;n++,scroller=scroller.parentElement){
    if(scroller.clientHeight>0&&scroller.scrollHeight>scroller.clientHeight+1&&/auto|scroll|hidden/.test(view.getComputedStyle(scroller).overflowY))break;
  }
  const area=scroller?.getBoundingClientRect(),top=Math.max(0,area?.top||0)+4,bottom=Math.min(view.innerHeight-64,(area?.bottom||view.innerHeight)-4);
  // Reveal the complete owned card when it fits; oversized cards keep the active control visible.
  const target=context?.contains(node)&&context.getBoundingClientRect().height<=bottom-top?context:node;
  const before=target.getBoundingClientRect();
  const start=scroller?.scrollTop||0;
  // In a page of ours (`fromTop`), what fits in the first screen is shown from the top of the page: the heading and
  // the labels above the first controls have no focus of their own, so nothing else would bring them back once
  // the page has moved. Never asked for a page of Steam's.
  const home=fromTop&&!!scroller&&start>0&&before.bottom+start<=bottom;
  const delta=home?-start:before.bottom>bottom?before.bottom-bottom:before.top<top?before.top-top:0;
  if(delta){if(scroller)scroller.scrollTop=Math.max(0,Math.min(scroller.scrollHeight-scroller.clientHeight,start+delta));else node.scrollIntoView({block:'nearest',inline:'nearest',behavior:'auto'});}
  return {status:delta?'adjusted':'visible',before:Math.round(before.bottom),after:Math.round(target.getBoundingClientRect().bottom),safe:Math.round(bottom),from:Math.round(start),to:Math.round(scroller?.scrollTop||0)};
}

/** One cancellable observation per user focus, never a focus command or render loop. */
export function useManagedLibraryVisibility(onPrefetch:()=>void){
  const ref=useRef<HTMLDivElement>(null),pending=useRef<{view:Window;timer:number}|null>(null);
  const cancel=()=>{if(pending.current){pending.current.view.clearTimeout(pending.current.timer);pending.current=null;}};
  useEffect(()=>cancel,[]);
  const schedule=()=>{
    const node=ref.current,view=node?.ownerDocument.defaultView;if(!node||!view)return;
    if(pending.current)return; // DOM and Steam's gamepad event can describe the same move.
    onPrefetch();node.dataset.gdManagedReveal=JSON.stringify({status:'pending'});
    const timer=view.setTimeout(()=>{
      pending.current=null;
      if(!node.isConnected||!steamWindowInFront(node.ownerDocument)||!node.matches(':focus,.gpfocus')){node.dataset.gdManagedReveal=JSON.stringify({status:'left'});return;}
      node.dataset.gdManagedReveal=JSON.stringify(revealManagedLibraryCard(node));
    },250);
    pending.current={view,timer};
  };
  return {ref,onFocus:schedule,onGamepadFocus:schedule,onBlur:cancel,onGamepadBlur:cancel};
}
