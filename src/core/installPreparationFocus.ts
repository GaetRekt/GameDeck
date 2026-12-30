import { useEffect, useState } from 'react';
import { usePreparationEntryFocus } from './preparationEntryFocus';

/** A single entry handoff; late metadata and ordinary renders never steal focus. */
export function useInstallPreparationFocus(root:{current:HTMLElement|null},sourceStep:boolean,busy=false) {
  const [flow,setFlow]=useState<'row'|'column'>('row');
  useEffect(()=>{
    const media=root.current?.ownerDocument.defaultView?.matchMedia?.('(max-width:760px)');if(!media)return;
    const changed=()=>setFlow(media.matches?'column':'row');changed();
    media.addEventListener?.('change',changed);return()=>media.removeEventListener?.('change',changed);
  },[]);
  usePreparationEntryFocus(root,sourceStep,busy);
  return flow;
}
