import { useLayoutEffect, useRef, useState } from 'react';
import { useFocusHandoff } from './focusHandoff';
import { onCapture } from './inputBus';
import { tr } from './i18n';

// « Installer » first when it can be pressed — one A installs; otherwise the first choice it waits for.
const ENTRY = ['.gd-primary-install','.gd-method-transport-row button','[data-gd-method-selector] button','.gd-install-retry button','.gd-location-selector button',`[aria-label="${tr('Voir les détails techniques','Show the technical details')}"]`];  // the same words as the footer's button
/** One destination per entry. Steam may acknowledge focus only on a later frame. */
export function usePreparationEntryFocus(root:{current:HTMLElement|null},sourceStep:boolean,busy:boolean) {
  const handoff=useFocusHandoff(),[,render]=useState(0);
  const epoch=useRef({cancelled:true,armed:false,target:null as HTMLElement|null});
  const loading=useRef(busy);loading.current=busy;
  useLayoutEffect(()=>{
    const state={cancelled:sourceStep,armed:false,target:null as HTMLElement|null};epoch.current=state;
    const doc=root.current?.ownerDocument;
    const cancel=()=>{state.cancelled=true;};
    const off=onCapture(doc,['keydown','vgp_onbuttondown','pointerdown'],cancel,'preparationEntryFocus');
    return()=>{cancel();off();};
  },[sourceStep]);
  useLayoutEffect(()=>{
    const state=epoch.current;
    // A lookup that starts drops the destination chosen before it (« Actualiser » while « Installer » waited for the methods).
    if(busy){state.armed=false;state.target=null;return;}
    if(sourceStep||state.cancelled||state.armed)return;
    state.armed=true;
    handoff(()=>{
      if(epoch.current!==state||state.cancelled||loading.current)return null;
      if(state.target)return state.target.isConnected?state.target:null;
      const el=root.current,win=el?.ownerDocument.defaultView;
      for(const selector of ENTRY){
        const target=Array.from(el?.querySelectorAll<HTMLElement>(selector)||[]).find(node=>{
          const css=win?.getComputedStyle(node);
          return !node.matches(':disabled,[aria-disabled="true"]')&&node.getBoundingClientRect().width>0&&css?.display!=='none'&&css?.visibility!=='hidden';
        });
        if(target){state.target=target;return target;}
      }
      return null;
    });
    render(n=>n+1); // A settled lookup may be the final render: schedule this handoff once.
  },[sourceStep,busy]);
}
