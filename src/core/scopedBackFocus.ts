import { useLayoutEffect, useRef } from 'react';
import { firstControl, useFocusHandoff } from './focusHandoff';
import { steamWindowInFront } from './steamWindowFront';
import { onCapture } from './inputBus';

/** One explicit Back intention, cancelled by any later input or unmount. */
export function useScopedBackFocus(root:{current:HTMLElement|null},identity:string,selector:string,enabled=true,report?:(sample:any)=>void) {
  const generation=useRef(0),handoff=useFocusHandoff(report);
  useLayoutEffect(()=>{
    const current=++generation.current,el=root.current;
    if(!enabled||!el||!selector)return;
    const doc=el.ownerDocument,cancel=()=>{generation.current++;};
    const off=onCapture(doc,['keydown','vgp_onbuttondown','pointerdown'],cancel,'scopedBackFocus');
    handoff(()=>generation.current===current&&el.isConnected&&steamWindowInFront(doc)?firstControl(el.querySelector(selector)):null);
    return()=>{generation.current++;off();};
  },[identity,selector,enabled]);
}
