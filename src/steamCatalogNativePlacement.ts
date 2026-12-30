/** Find the action row outside narrow native Play wrappers that clip children. */
export function nativeCompanionPlacement(play: HTMLElement, width = 160): {parent:HTMLElement;anchor:HTMLElement} | null {
  const win = play.ownerDocument.defaultView, button = play.getBoundingClientRect();
  if (!win) return null;
  let anchor:HTMLElement = play;
  for (let depth=0; depth<6; depth++) {
    const parent=anchor.parentElement;
    if (!parent) break;
    const rect=parent.getBoundingClientRect(), style=win.getComputedStyle(parent);
    const row=style.display==='flex' && !style.flexDirection.startsWith('column');
    const aligned=rect.height<=Math.max(120,button.height*2) && rect.top<=button.top+8 && rect.bottom>=button.bottom-2;
    if (row && aligned && rect.width>=button.width+width+24 && !['hidden','clip'].includes(style.overflowX)) return {parent,anchor};
    anchor=parent;
  }
  return null;
}

/** Inset only owned content when a themed tab bar overlays the next flow sibling. */
export function nativeSupplementTopInset(bar:Pick<DOMRect,'bottom'|'height'>,host:Pick<DOMRect,'top'>):number {
  const overlap=bar.bottom-host.top;
  return overlap>0&&overlap<=Math.max(180,bar.height*3)?Math.ceil(overlap+16):0;
}


/** Compare layout positions, excluding scroll motion unique to either subtree. */
export function nativeSupplementLayoutInset(bar:HTMLElement,host:HTMLElement):number {
  const offset=(node:HTMLElement,other:HTMLElement)=>{
    let value=0,parent=node.parentElement;
    for(let depth=0;parent&&depth<40;depth++,parent=parent.parentElement){
      if(!parent.contains(other))value+=Number(parent.scrollTop)||0;
    }
    return value;
  };
  const b=bar.getBoundingClientRect(),h=host.getBoundingClientRect();
  return nativeSupplementTopInset({bottom:b.bottom+offset(bar,host),height:b.height},{top:h.top+offset(host,bar)});
}
