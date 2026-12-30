import { useContext, useEffect, useRef, useState } from 'react';
import { DialogButton } from '@decky/ui';
import { sanitizeFrontendError } from './frontendError';
import { tr } from './i18n';
import { CxRow, CxStatus, CxSwitch, CxSwitchRow, GdSurface, gdFont } from '../ui/gd';
import { gx } from './gdLook';

/** A setting of a GameDeck screen; an in-flight action stays in Steam's navigation graph.
 * A setting that turns on or off (`switchOn`, `SettingSwitch`) shows the console's one switch (CxSwitch): the state by the
 * knob's place and the rail's colour, never a word written after the label; Steam's legend says what A does.
 * In a full-screen page it is a line of the kit — CxSwitchRow for a switch, CxRow for an entry or an action: the line takes
 * the accent's fill under the focus, with and without a theme. In the Quick Access panel (and outside a GameDeck screen) it
 * stays Steam's DialogButton, at Steam's scale. */
const SWITCH_FOCUS_CSS = `[data-gd-settings-control].gpfocus,[data-gd-settings-control]:focus-visible{--cx-switch-off:color-mix(in srgb, ${gx.onAccent} 28%, transparent);--cx-switch-knob-off:${gx.onAccent};--cx-switch-on:${gx.onAccent};--cx-switch-knob-on:${gx.accent}}`;
export function SettingsControl({children,description,layout:_layout,style,onClick,switchOn,...props}:any) {
  const [busy,setBusy]=useState(false),[error,setError]=useState('');
  const locked=useRef(false),mounted=useRef(true);
  useEffect(()=>{mounted.current=true;return()=>{mounted.current=false;};},[]);
  const activate=async(event:any)=>{
    if(locked.current||props.disabled||props['aria-disabled'])return;
    locked.current=true;setError('');
    try {
      const result=onClick?.(event);
      if(result&&typeof result.then==='function'){
        if(mounted.current)setBusy(true);
        await result;
      }
    } catch(reason) {
      if(mounted.current)setError(sanitizeFrontendError(reason));
    } finally {
      locked.current=false;if(mounted.current)setBusy(false);
    }
  };
  const state=typeof switchOn==='boolean'?switchOn:null;
  const surface=useContext(GdSurface);
  // Steam's footer says what A does — a switch turns on or off, an entry opens, a fold unfolds.
  const legend=props.onOKActionDescription??(state!==null?(state?tr('Désactiver','Turn off'):tr('Activer','Turn on'))
    :props['data-gd-folded-section']?(props['aria-expanded']?tr('Replier','Fold'):tr('Déplier','Unfold'))
    :props['data-gd-settings-category']||props['data-gd-settings-open']||props['data-gd-home-open']?tr('Ouvrir','Open'):undefined);
  if(surface.styled&&!surface.panel){
    // the line's own props: its data-* and aria-* marks, preferredFocus…; what A does is the line's legend
    const {onOKActionDescription:_ok,disabled:_off,'aria-disabled':_aria,'aria-pressed':_pressed,'aria-expanded':expanded,...own}=props;
    const off=!!(props.disabled||props['aria-disabled']);
    const words=description||busy||error?<>{description}
      {busy&&<CxStatus tone="busy" label={tr('En cours…','Working…')} style={{marginTop:5}}/>}
      {error&&<CxStatus tone="error" label={<>{tr('Action impossible : ','Action failed: ')}{error}</>} style={{marginTop:5}}/>}</>:undefined;
    const marks={...own,'data-gd-settings-control':true,'aria-busy':busy||undefined,'aria-disabled':off||undefined,'aria-expanded':expanded};
    if(state!==null)return <CxSwitchRow label={children} description={words} on={state} disabled={off||busy} onChange={()=>void activate(undefined)} props={marks}/>;
    return <CxRow label={children} description={words} onActivate={()=>void activate(undefined)} legend={{ok:off?'':legend}} props={marks}
      style={{marginBottom:props['data-gd-settings-category']===undefined?12:0,...style,...(off&&!busy?{opacity:.55}:busy?{opacity:.65}:{})}}/>;
  }
  return <DialogButton {...props} onOKActionDescription={legend} data-gd-settings-control onClick={activate}
    aria-disabled={busy||props['aria-disabled']||undefined} aria-busy={busy||undefined}
    aria-pressed={state!==null?state:props['aria-pressed']}
    style={{width:'100%',minWidth:0,display:'block',marginBottom:props['data-gd-settings-category']===undefined?12:0,padding:'12px 16px',textAlign:'left',whiteSpace:'normal',...style,...(busy?{opacity:.65}:{})}}>
    <span style={{display:'flex',alignItems:'center',justifyContent:'space-between',gap:12,fontSize:gdFont.body,fontWeight:600}}>
      <span style={{minWidth:0,overflowWrap:'break-word'}}>{children}</span>{state!==null&&<><style>{SWITCH_FOCUS_CSS}</style><CxSwitch on={state} label={typeof children==='string'?children:undefined}/></>}
    </span>
    {description&&<span style={{display:'block',fontSize:gdFont.meta,opacity:.7,lineHeight:1.5,marginTop:5,fontWeight:400,overflowWrap:'break-word'}}>{description}</span>}
    {busy&&<CxStatus tone="busy" label={tr('En cours…','Working…')} style={{marginTop:5}}/>}
    {error&&<CxStatus tone="error" label={<>{tr('Action impossible : ','Action failed: ')}{error}</>} style={{marginTop:5}}/>}
  </DialogButton>;
}

/** A setting that is on or off — its label, and its state shown by the console's switch. */
export function SettingSwitch({on,...props}:any) {
  return <SettingsControl {...props} switchOn={on===true}/>;
}
