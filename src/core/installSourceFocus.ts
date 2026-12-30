import { useEffect } from 'react';
import { focusFirstIn } from '../controllerModalNav';

/** One explicit step-back intent; no focus changes on ordinary list rerenders. */
export function useInstallSourceFocus(root:{current:HTMLElement|null},sourceStep:boolean,index:number,intent:{current:boolean}) {
  useEffect(()=>{
    if(!sourceStep||!intent.current)return;
    intent.current=false;
    const win=root.current?.ownerDocument.defaultView;if(!win)return;
    const timer=win.setTimeout(()=>focusFirstIn(root.current,'[data-gd-source-choice="'+index+'"]'),100);
    return()=>win.clearTimeout(timer);
  },[sourceStep,index]);
}
