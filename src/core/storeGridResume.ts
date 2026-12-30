import { useLayoutEffect } from 'react';
import { useFocusHandoff } from './focusHandoff';
import { steamWindowInFront } from './steamWindowFront';
import { consumeStoreSessionResume } from './storeSessionState';
import { onCapture } from './inputBus';

/** One Steam Back intent, resolved when its exact card mounts. User input wins. */
export function useStoreGridResume(root:{current:HTMLElement|null},enabled:boolean,id:string) {
  const handoff=useFocusHandoff();
  useLayoutEffect(()=>{
    if(!enabled||!consumeStoreSessionResume('catalog-alternative')||!id)return;
    const doc=root.current?.ownerDocument;let cancelled=false;
    const cancel=()=>{cancelled=true;};
    const off=onCapture(doc,['vgp_onbuttondown','keydown'],cancel,'storeGridResume',{once:true});
    handoff(()=>{
      const node=root.current;
      if(cancelled||!node||!steamWindowInFront(node.ownerDocument))return null;
      return Array.from(node.querySelectorAll<HTMLElement>('[data-gd-store-game-id]')).find(el=>el.getAttribute('data-gd-store-game-id')===id)||null;
    });
    return off;
  },[]);
}
