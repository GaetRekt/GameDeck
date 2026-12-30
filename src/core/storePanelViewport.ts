import {useEffect, useRef, type RefObject} from 'react';
import {MANAGED_LIBRARY_VIEWPORT_CSS} from './managedLibraryViewportStyles';
import {revealManagedLibraryCard as revealControl} from './managedLibraryVisibility';
import {steamWindowInFront} from './steamWindowFront';
import {LEGEND,PAGE} from '../shared/storeLayout';
import {placeUnderScene} from './storePage';

// Scoped GameDeck geometry: utility panels and store shelves never scroll Steam’s footer.
// [data-gd-store-layout][data-gd-store-panel-layout]: The page ends where Steam's legend starts, and keeps its margins inside:
//   the ring of a tile, the scene's picture are never cut.
export const STORE_PANEL_VIEWPORT_CSS=MANAGED_LIBRARY_VIEWPORT_CSS.split('[data-gd-library-layout]').join('[data-gd-store-panel-layout]')+`
[data-gd-store-layout][data-gd-store-panel-layout]{padding-bottom:var(--gamepadui-current-footer-height,${LEGEND}px)}
[data-gd-store-panel-layout]>[data-gd-store-sidebar]{height:auto}
[data-gd-store-panel-layout] [data-gd-store-page]{padding:24px ${PAGE}px 0}
[data-gd-store-panel-layout] [data-gd-store-page-content]{padding-bottom:24px}
[data-gd-store-panel-layout] [data-gd-store-page][data-gd-store-tiles]{padding-top:0}
[data-gd-store-panel-layout] [data-gd-store-tiles]>[data-gd-store-page-content]{padding-bottom:0}
@media(max-width:1000px){[data-gd-store-panel-layout] [data-gd-store-page]:not([data-gd-store-tiles]){padding-left:20px;padding-right:20px}}
`;
export function usesStoreShelfViewport(view:string){return view==='catalog-discovery'||view==='catalog-alternative';}
export function usesStorePanelViewport(view:string,selectedTab:number){
  return view==='community-launchers'||selectedTab===4||view==='settings'||view.startsWith('settings:')||view==='catalog'||view==='operations'||view==='downloads'||view.startsWith('torrent:');
}

/** One cancellable visibility adjustment per focus/layout event, never a focus command. */
export function useStorePanelVisibility(page:RefObject<HTMLDivElement>,enabled:boolean,view=''){   // `view`: another page is another element to watch
  const pending=useRef<{view:Window;timer:number;node:HTMLElement}|null>(null);
  const cancel=()=>{if(pending.current){pending.current.view.clearTimeout(pending.current.timer);pending.current=null;}};
  const schedule=(node:HTMLElement)=>{
    const view=node?.ownerDocument?.defaultView;
    if(!enabled||!view||!page.current?.contains(node)||node.closest('[role="dialog"]'))return;
    if(pending.current?.node===node)return;
    cancel();const timer=view.setTimeout(()=>{
      pending.current=null;
      if(!node.isConnected||!steamWindowInFront(node.ownerDocument)||!(node===node.ownerDocument.activeElement||node.matches('.gpfocus')))return;
      // a page of shelves keeps its scene at its top; a game's sheet over it scrolls by itself (the kit's)
      if(node.closest('[data-cx-sheet]'))return;
      if(page.current?.hasAttribute('data-gd-store-tiles')){placeUnderScene(page.current,node);return;}
      node.dataset.gdPanelReveal=JSON.stringify(revealControl(node,node.closest<HTMLElement>('[data-gd-download-key]'),true));
    },250);
    pending.current={view,timer,node};
  };
  useEffect(()=>{
    const root=page.current,view=root?.ownerDocument.defaultView;
    const content=root?.querySelector('[data-gd-store-page-content]');
    const Observer=(view as (Window&typeof globalThis)|null)?.ResizeObserver;
    if(!enabled||!root||!content||!Observer)return cancel;
    // Late shelves/facets or themed text can move a focused control without a focus event.
    const observer=new Observer(()=>{
      const node=root.querySelector<HTMLElement>('.gpfocus')||root.ownerDocument.activeElement;
      if(node)schedule(node as HTMLElement);
    });
    observer.observe(content);
    return()=>{observer.disconnect();cancel();};
  },[enabled,view]);
  return {
    onFocusCapture:(event:any)=>schedule(event.target as HTMLElement),
    onBlurCapture:(event:any)=>{if(pending.current?.node===event.target)cancel();},
  };
}
