import {useContext,useEffect,useReducer} from 'react';
import {CxSelect,GdSurface} from '../ui/gd';
import {StoreFilterControl,StoreFilterStyles,type StoreFilterOption} from './storeFilterControl';
import {tr} from './i18n';

const KEPT_MS=30000,EVENT='gamedeck-setting-choice';
// What was picked in a menu, until the settings read back say the same. A menu opened from the panel makes Steam
// unmount the panel: the settings are read again when it comes back, and that reading can arrive before the write.
const picked:Record<string,{value:string;at:number}>={};

/** The value to show for a setting: the one just picked, else the one stored. */
export function pickedSetting(name:string,stored:string,now=Date.now()):string{
  const kept=picked[name];
  if(!kept)return stored;
  if(kept.value===stored||now-kept.at>KEPT_MS){delete picked[name];return stored;}
  return kept.value;
}

/** A setting with a few named values: a press opens them, the one in force is shown. */
export function SettingChoice({name,label,value,options,description,persist}:{name:string;label:string;value:string;options:StoreFilterOption[];description?:string;persist:(value:string)=>Promise<boolean|void>|boolean|void}){
  const [,again]=useReducer((count:number)=>count+1,0);
  const surface=useContext(GdSurface);
  useEffect(()=>{const on=()=>again();window.addEventListener(EVENT,on);return()=>window.removeEventListener(EVENT,on);},[]);
  const shown=pickedSetting(name,value);
  const choose=(next:string)=>{
    if(next===shown)return;
    picked[name]={value:next,at:Date.now()};again();
    void Promise.resolve().then(()=>persist(next)).then(ok=>ok!==false,()=>false).then(ok=>{
      if(!ok&&picked[name]?.value===next)delete picked[name];        // refused: the stored value is shown again
      try{window.dispatchEvent(new CustomEvent(EVENT));}catch{}
    });
  };
  const listed=options.some(option=>option.data===shown)?options:[...options,{data:shown,label:tr('Réglage non reconnu','Unknown setting')}];
  // On a full-screen page (the Settings' own page): the kit's list (CxSelect), never Steam's blue-grey menu
  if(!surface.panel&&surface.styled)return <div data-gd-setting-choice={name} style={{width:'100%'}}>
    <CxSelect label={label} description={description} value={shown} options={listed.map(option=>[option.data,option.label] as const)} onChange={choose}/>
  </div>;
  return <div data-gd-setting-choice={name} style={{width:'100%',marginBottom:12}}>
    <StoreFilterStyles/><StoreFilterControl label={label} value={shown} defaultValue={shown} options={listed} onChange={choose}/>
    {description&&<div data-gd-setting-choice-note style={{fontSize:'var(--gd-fs-meta,13px)',opacity:.65,lineHeight:1.5,marginTop:5,overflowWrap:'break-word'}}>{description}</div>}
  </div>;
}
