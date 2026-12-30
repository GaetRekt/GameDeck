import {useEffect,useRef,type RefObject} from 'react';

/** In the panel, a view is shown from its top whenever the focused control fits in its first screen — the first one does. Its title has no focus of its
 * own and Steam only brings the focused control into sight: opened from an entry low in the home, « Sources » and
 * « Découvrir » came up with their title above the panel. The panel scrolls in a
 * container of Steam's; only its position is set, and only when the first control still fits below the title. */
export function useQamScreenTop(ref:RefObject<HTMLElement>,enabled:boolean){
  const pending=useRef<{view:Window;timer:number}|null>(null);
  const cancel=()=>{if(pending.current){pending.current.view.clearTimeout(pending.current.timer);pending.current=null;}};
  useEffect(()=>cancel,[]);
  return {onFocusCapture:(event:any)=>{
    const root=ref.current,node=event.target as HTMLElement,view=root?.ownerDocument.defaultView;
    if(!enabled||!root||!view||!node||!root.contains(node))return;
    cancel();
    const timer=view.setTimeout(()=>{
      pending.current=null;
      if(!root.isConnected||!(node===root.ownerDocument.activeElement||node.matches('.gpfocus')))return;
      let scroller:HTMLElement|null=root.parentElement;
      for(let n=0;scroller&&n<14;n++,scroller=scroller.parentElement)if(/auto|scroll/.test(view.getComputedStyle(scroller).overflowY)&&scroller.scrollHeight>scroller.clientHeight+1)break;
      if(!scroller||scroller.scrollTop<=0)return;
      if(node.getBoundingClientRect().bottom+scroller.scrollTop<=scroller.getBoundingClientRect().bottom-8)scroller.scrollTop=0;
    },250);
    pending.current={view,timer};
  },onBlurCapture:cancel};
}

