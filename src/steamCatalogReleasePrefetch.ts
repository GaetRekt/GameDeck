import { useEffect } from 'react';
import { safeRpcWithin } from './steamCatalogState';

/** Warm live release choices without blocking the Steam details page or its focus tree.
 * A game not installed said « 14 versions » — the releases the catalogue kept at its last
 * sync — and its install window « 16 versions available », the provider's list of the moment. The page now reads the
 * same live list (after 1.5 s on the page: passing pages ask nothing), so both say the same number. */
export function useCatalogReleasePrefetch(g:any,setG:(next:any)=>void){
  useEffect(()=>{
    if(!g?.id||(g.installed&&!(g.update_available||g.update_unknown_version)))return;
    let alive=true;
    const t=setTimeout(()=>{void safeRpcWithin(45000,'get_catalog_release_choices',g.id).then((r:any)=>{
      if(!alive||!r?.ok||!Array.isArray(r.items)||!r.items.length)return;
      setG((prev:any)=>String(prev?.id||'')===String(g.id)?{...prev,sources:r.items,source_count:r.items.length}:prev);
    }).catch(()=>{});},g.installed?120:1500);
    return()=>{alive=false;clearTimeout(t);};
  },[g.id,g.installed,g.update_available,g.update_unknown_version,g.update_version]);
}
