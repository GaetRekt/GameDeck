import { useEffect } from 'react';
import type { CatalogGame } from './steamCatalogState';
import { prefetchCatalogMedia } from './core/progressiveMedia';
import { applyArtwork } from './steamCatalogArtwork';

export function useCatalogMediaPrefetch(g:CatalogGame,appId:number){
  useEffect(()=>{
    let alive=true,timer:ReturnType<typeof setTimeout>|undefined,attempt=0;
    const write=async()=>{
      if(!alive||!appId||g.steam_native_link||g.adopted_shortcut||g.adopted_external)return;
      try{
        const result=await applyArtwork(appId,g,false,['hero','header','logo'],()=>alive);
        if(alive&&result?.deferred&&++attempt<32)timer=setTimeout(write,2000);
      }catch{}
    };
    void prefetchCatalogMedia(g.id,['hero','header','logo'],'detail').then(write).catch(()=>{});
    return()=>{alive=false;clearTimeout(timer);};
  },[g.id,appId,g.steam_native_link,g.adopted_shortcut,g.adopted_external,g.artwork?.hero,g.artwork?.header,g.artwork?.logo]);
}
