import React, {useLayoutEffect, useRef} from 'react';
import {Focusable} from '@decky/ui';
import {guarded} from './components/errorBoundary';
import {bindStoreHeaderClearance} from './core/storeHeaderClearance';
import {SteamDownloadsRuntimeContext} from './steamDownloadsContext';
import {GameDeckDownloadsInline} from './steamDownloadsInline';
import {DOWNLOADS_CSS} from './steamDownloadsStyles';
import {useSteamDownloadsRuntime} from './steamDownloadsRuntime';
import { tr } from './core/i18n';

/**
 * Steam's Downloads page, whole, in the route frame (same navigation tree). No GameDeck block above the
 * page, which looked laid over it — each GameDeck line is drawn inside Steam's page, where
 * Steam shows the same state (steamDownloadsInline.tsx). The frame only clears Steam's top bar and footer legend.
 */
export function DownloadsRouteLayout({children,pageRef}:{children:any;pageRef:React.MutableRefObject<HTMLDivElement|null>}){
  const runtime=useSteamDownloadsRuntime(),root=useRef<HTMLElement|null>(null);
  useLayoutEffect(()=>bindStoreHeaderClearance(root.current),[]);
  return <SteamDownloadsRuntimeContext.Provider value={runtime}>
    <Focusable ref={root as any} flow-children="column" className="gd-downloads-route-frame" data-gamedeck-downloads-route="1"
      style={{display:'flex',flexDirection:'column',flex:'1 1 auto',width:'100%',height:'100%',minHeight:0,boxSizing:'border-box',paddingTop:'calc(var(--gd-steam-header-height,40px) + 8px + env(safe-area-inset-top,0px))',paddingBottom:'calc(var(--gamepadui-current-footer-height,40px) + 8px + env(safe-area-inset-bottom,0px))'}}>
      <style>{DOWNLOADS_CSS}</style>
      <div ref={pageRef} className="gd-downloads-route-page" data-gd-steam-content="" style={{flex:'1 1 auto',minHeight:40,position:'relative',display:'flex',flexDirection:'column',overflow:'hidden'}}>{children}</div>
      {guarded(tr('Téléchargements du Catalogue','The Catalog downloads'),<GameDeckDownloadsInline pageRef={pageRef}/>)}
    </Focusable>
  </SteamDownloadsRuntimeContext.Provider>;
}
