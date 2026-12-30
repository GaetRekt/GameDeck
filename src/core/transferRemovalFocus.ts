import { useRef, useState } from 'react';
import { firstControl, useFocusHandoff } from './focusHandoff';
import { focusLost, shownElement } from './focusReturn';
import { steamWindowInFront } from './steamWindowFront';

/** A confirmed cancellation may remove the highlighted row, including the last one. */
export function transferRemovalTarget(root:HTMLElement|null,key:string):HTMLElement|null {
  if(!root||!shownElement(root)||!steamWindowInFront(root.ownerDocument)||!focusLost(root.ownerDocument))return null;
  const rows=Array.from(root.querySelectorAll<HTMLElement>('[data-gd-download-key]'));
  if(rows.some(row=>row.getAttribute('data-gd-download-key')===key))return null;
  return firstControl(root.querySelector('[data-gd-download-empty-action]'))||firstControl(rows[0]);
}

export function useTransferRemovalFocus() {
  const rootRef=useRef<HTMLElement>(null),handoff=useFocusHandoff();
  const [,redraw]=useState(0);
  const afterRemoval=(key:string)=>{
    // Start the bounded handoff after confirmation/RPC, not before a potentially
    // long modal. The row may already be gone, so request the observing render.
    handoff(()=>transferRemovalTarget(rootRef.current,key));
    redraw(value=>value+1);
  };
  return {rootRef,afterRemoval};
}
