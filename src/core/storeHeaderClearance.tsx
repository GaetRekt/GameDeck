import { useEffect, useRef } from 'react';

/** Read the native header height, write only our own layout token. No hashed class. */
export function bindStoreHeaderClearance(root:HTMLElement|null) {
  const doc=root?.ownerDocument,win=doc?.defaultView;
  if(!root||!doc||!win)return ()=>{};
  const key='--gd-steam-header-height',previous=root.style.getPropertyValue(key);
  let header:Element|null=null;
  const observer=typeof win.ResizeObserver==='function'?new win.ResizeObserver(()=>update()):null;
  const update=()=>{
    const next=doc.querySelector('.FlexGrowUniversalSearch');
    if(next!==header){if(header)observer?.unobserve(header);header=next;if(header)observer?.observe(header);}
    const height=header?.getBoundingClientRect().height||40;
    root.style.setProperty(key,`${Math.max(40,height)}px`);
  };
  update();win.addEventListener('resize',update);
  const late=header?0:win.setTimeout?.(update,1500);   // bound once for every rubric: Steam's header may come after the page
  return()=>{if(late)win.clearTimeout(late);observer?.disconnect();win.removeEventListener('resize',update);if(previous)root.style.setProperty(key,previous);else root.style.removeProperty(key);};
}

export function StoreHeaderClearance() {
  const anchor=useRef<HTMLSpanElement>(null);
  // Bound on the layout, so that the sidebar's brand clears the header too (it was cut under any theme that paints it).
  useEffect(()=>bindStoreHeaderClearance(anchor.current?.closest<HTMLElement>('[data-gd-store-layout]')||anchor.current?.closest<HTMLElement>('[data-gd-store-main]')||null),[]);
  return <span hidden ref={anchor}/>;
}
