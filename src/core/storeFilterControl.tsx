import {Dropdown} from '@decky/ui';
import {useLayoutEffect,useRef} from 'react';
import {useFocusHandoff} from './focusHandoff';
import {beginPanelMenuReturn,consumePanelMenuFocus} from './settingsModalReturn';
import { tr } from './i18n';
import { gx } from './gdLook';
export type StoreFilterOption={data:string;label:string};
const CSS=`
[data-gd-filter-control]{min-width:0;box-sizing:border-box;padding:6px 10px;border:1px solid color-mix(in srgb,currentColor 16%,transparent);border-radius:9px;background:var(--gamedeck-surface,color-mix(in srgb,currentColor 4%,transparent))}
[data-gd-filter-control][data-active]{border-color:color-mix(in srgb,${gx.accent} 65%,transparent)}
[data-gd-filter-control]:focus-within{border-color:${gx.accent}}
[data-gd-filter-caption]{display:block;font-size:var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)));line-height:16px;opacity:.65;margin-bottom:2px}
[data-gd-filter-control] button{box-sizing:border-box;min-width:0!important;width:100%!important;max-width:100%;min-height:36px;margin:0!important;text-align:left;font-size:var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))}
[data-gd-filter-value]{display:block;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
[data-gd-store-catalog-toolbar] [data-gd-filter-action]{width:100%;height:100%;min-height:44px;text-align:left}
`;
// One native menu at a time: the page it was opened from is kept in case the panel is unmounted meanwhile.
let finish=()=>{};
export function StoreFilterStyles(){return <style>{CSS}</style>;}
/** Steam owns the menu, focus and theme; changing an option never cycles unrelated values. */
export function StoreFilterControl({label,value,options,onChange,defaultValue='all'}:{label:string;value:string;options:StoreFilterOption[];onChange:(value:string)=>void;defaultValue?:string}){
  const current=options.find(x=>x.data===value),root=useRef<HTMLDivElement>(null),handoff=useFocusHandoff();
  // Back on a remounted panel after this menu: the focus returns to this filter, not to the top of the catalogue.
  useLayoutEffect(()=>{if(consumePanelMenuFocus(label))handoff(()=>root.current?.querySelector<HTMLElement>('button')||null);},[]);
  return <div ref={root} data-gd-filter-control data-active={value!==defaultValue||undefined} role="group" aria-label={label} title={`${label} : ${current?.label||value}`}>
    <span data-gd-filter-caption>{label}</span>
    <Dropdown menuLabel={label} focusable rgOptions={options} selectedOption={current?.data} strDefaultLabel={tr("Sélection indisponible","Selection unavailable")}
      onMenuWillOpen={show=>{finish=beginPanelMenuReturn(label);show();}}
      renderButtonValue={node=><span data-gd-filter-value>{node}</span>}
      onChange={option=>{const next=String(option?.data??'');if(options.some(x=>x.data===next))onChange(next);finish();}}/>
  </div>;
}
