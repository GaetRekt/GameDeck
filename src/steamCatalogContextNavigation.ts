import { useEffect, type RefObject } from 'react';
import { takeSteamFocus } from './core/steamFocus';
import { traceUi } from './core/uiTrace';
import { onCapture, take } from './core/inputBus';

const UP=9,DOWN=10;
function rect(el:HTMLElement){try{const r=el.getBoundingClientRect(),s=el.ownerDocument.defaultView?.getComputedStyle(el);return el.isConnected&&r.width>4&&r.height>4&&s?.display!=='none'&&s?.visibility!=='hidden'?r:null;}catch{return null;}}
const consume=(event:any,into?:HTMLElement|null)=>take(event,'steamCatalogContextNavigation',into);
/** Connect only owned panel stops to the active native tab, on explicit controller input. */
export function contextPanelButton(root:HTMLElement,tab:HTMLElement|null,event:any){
  const button=Number(event?.detail?.button),target=event?.target as HTMLElement|null;
  if(!target||![UP,DOWN].includes(button)||!tab||!rect(root)||!rect(tab))return;
  const stops=Array.from(root.querySelectorAll<HTMLElement>('[data-gd-native-stop]')).filter(el=>!!rect(el));
  let next:HTMLElement|null=null;
  if(!root.contains(target)){
    if(button!==DOWN||!(target===tab||tab.contains(target)))return;
    next=stops[0]||null;
  }else{
    const current=target.closest<HTMLElement>('[data-gd-native-stop]');if(!current)return;
    const scroll=current.matches('[data-gd-native-scroll]')?current:null;
    if(scroll&&((button===DOWN&&scroll.scrollTop+scroll.clientHeight<scroll.scrollHeight-2)||(button===UP&&scroll.scrollTop>2))){
      scroll.scrollBy({top:(button===DOWN?1:-1)*Math.max(80,scroll.clientHeight*.7),behavior:'auto'});consume(event);return;
    }
    const origin=rect(current);if(!origin)return;
    const direction=button===DOWN?1:-1;
    // The activity summary and news are adjacent columns whose heights can overlap.
    // Follow their reading order so the first story and summary are never skipped.
    const activity=current.closest<HTMLElement>('[data-gd-native-activity]');
    const reading=activity&&root.contains(activity)?stops.filter(el=>activity.contains(el)):[];
    const position=reading.indexOf(current);
    next=position>=0?reading[position+direction]||null:null;
    const candidates=stops.filter(el=>el!==current).map(el=>({el,r:rect(el)!})).filter(({r})=>direction>0?r.top>=origin.bottom-4:r.bottom<=origin.top+4);
    candidates.sort((a,b)=>{const score=(r:DOMRect)=>(direction>0?r.top-origin.bottom:origin.top-r.bottom)*4+Math.abs((r.left+r.right-origin.left-origin.right)/2);return score(a.r)-score(b.r);});
    next=next||candidates[0]?.el||(button===UP?tab:null);
  }
  if(next&&takeSteamFocus(next,true)){traceUi('fiche Steam · contenu',root.contains(next)?'arrêt GameDeck accepté':'retour onglet natif accepté');consume(event,next);}
}
export function useContextPanelNavigation(ref:RefObject<HTMLElement>,tab:HTMLElement|null){
  useEffect(()=>{
    const root=ref.current,doc=root?.ownerDocument;if(!root||!doc)return;
    const handler=(event:Event)=>contextPanelButton(root,tab,event);
    return onCapture(doc,'vgp_onbuttondown',handler,'steamCatalogContextNavigation');
  },[ref,tab]);
}
