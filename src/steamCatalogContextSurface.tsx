import { Focusable } from '@decky/ui';
import { useRef, type ReactNode } from 'react';
import { useContextPanelNavigation } from './steamCatalogContextNavigation';
import { useManagedLibraryVisibility } from './core/managedLibraryVisibility';

/** One owned group in Steam's existing graph, without autoFocus or a replacement nav tree. */
export function NativeContextSurface({tab,children}:{tab:HTMLElement|null;children:ReactNode}){
  const ref=useRef<HTMLDivElement>(null);useContextPanelNavigation(ref,tab);
  return <Focusable ref={ref} flow-children="column" className="gd-native-tab-supplement-content" data-gd-native-context style={{pointerEvents:'auto'}}>{children}</Focusable>;
}
export function NativeContextReader({title,kind,children,scrollable=true}:{title:string;kind:string;children:ReactNode;scrollable?:boolean}){
  const visibility=useManagedLibraryVisibility(()=>{});
  return <Focusable {...visibility} noFocusRing data-gd-native-stop={kind} data-gd-native-scroll={scrollable||undefined} tabIndex={0} role="group" aria-label={title}
    className="gd-steam-context-block gd-native-reader" onActivate={()=>{}}>
    <h3 className="gd-steam-context-title">{title}</h3>{children}
  </Focusable>;
}
export function nativeWebUrl(raw:any):string{
  try{const u=new URL(String(raw||''));return u.protocol==='https:'&&!u.username&&!u.password?u.href:'';}catch{return '';}
}
