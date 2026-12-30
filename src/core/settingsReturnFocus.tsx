import { useRef, type ReactNode } from 'react';
import { useSettingsModalFocus } from './useSettingsModalFocus';
import { useScopedBackFocus } from './scopedBackFocus';

// The six pages of the settings, and the full view (opened from Avancé).
const categories = new Set(['general','downloads','games','saves','catalog','advanced','all']);
const subviews = new Set(['storage','catalog','qbit','dependencies','plugin-update','provider-registry','logs','onboarding']);

/** The control B coming back from `from` lands on ('' when none): the page left, « Vue complète » (opened from Avancé), the line that opened a sub-screen (full screen, « Général » is the view « settings »). */
export function settingsReturnSelector(view: string, from?: string): string { const category=String(from||'').replace(/^settings:/,''); return view==='settings'&&from?.startsWith('settings:')&&categories.has(category)?`[data-gd-settings-category="${category}"]`
  : view==='settings:advanced'&&from==='settings:all'?'[data-gd-settings-category="all"]':(view==='settings'||view.startsWith('settings:'))&&subviews.has(String(from))?`[data-gd-settings-open="${from}"]`:''; }

/** An explicit B return, scoped to this settings instance. Steam's enclosing QAM
 * autoFocus can override preferredFocus. Reuse the verified, bounded handoff;
 * ordinary rerenders and new user input must never restore an old intention. */
export function SettingsReturnFocus({ view, from, enabled = true, children }: {
  view: string; from?: string; enabled?: boolean; children: ReactNode;
}) {
  const root = useRef<HTMLDivElement>(null);
  useSettingsModalFocus(root, view);
  const selector=settingsReturnSelector(view,from);
  useScopedBackFocus(root,view+':'+from,selector,enabled,sample=>{
    if(root.current)root.current.dataset.gdSettingsFocus=JSON.stringify(sample);
  });
  return <div ref={root} data-gd-settings-page style={{ width: '100%', minWidth: 0 }}>{children}</div>;
}

const homeViews=new Set(['settings','catalog-discovery','catalog-alternative','catalog','library','library-manager','search','downloads','operations','history','sources']);
export function LocalGameModalFocus({view,children}:{view:string;children:ReactNode}) {
  const root=useRef<HTMLDivElement>(null);
  useSettingsModalFocus(root,view);
  return <div ref={root} data-gd-local-game style={{width:'100%',minWidth:0}}>{children}</div>;
}
export function SourcesReturnFocus({from,children}:{from?:string;children:ReactNode}) {
  const root=useRef<HTMLDivElement>(null);
  useSettingsModalFocus(root,'sources');
  useScopedBackFocus(root,String(from||''),from==='source-add'||from?.startsWith('source:')?'[data-gd-source-return="true"]':'');
  return <div ref={root} data-gd-settings-page style={{width:'100%',minWidth:0}}>{children}</div>;
}
export function LocalLibraryReturnFocus({from,children}:{from?:string;children:ReactNode}){
  const root=useRef<HTMLDivElement>(null);
  useScopedBackFocus(root,String(from||''),from?.startsWith('game:')?'[data-gd-local-return]':'');
  return <div ref={root} data-gd-local-library style={{width:'100%',minWidth:0}}>{children}</div>;
}
export function HomeReturnFocus({from,enabled=true,children}:{from?:string;enabled?:boolean;children:ReactNode}) {
  const root=useRef<HTMLDivElement>(null);
  useScopedBackFocus(root,String(from||''),homeViews.has(String(from))?`[data-gd-home-open="${from}"]`:'',enabled);
  return <div ref={root} data-gd-home-page style={{width:'100%',minWidth:0}}>{children}</div>;
}
