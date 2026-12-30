import {useEffect,useState} from 'react';
import {readSteamLanguage,steamLanguageLocale} from './steamLanguage';

// The language read last: a screen opened again draws in it at once, instead of a first time in English and once more after
let known:string|undefined;
/** One preference read per mounted screen, also following client language changes. */
export function useSteamLocale(){
  const [locale,setLocale]=useState<string|undefined>(known);
  useEffect(()=>{
    let active=true,sequence=0;
    const load=()=>{const token=++sequence;void readSteamLanguage().then(value=>{
      if(active&&token===sequence){known=steamLanguageLocale(value);setLocale(known);}
    });};
    const target=typeof window==='undefined'?null:window;
    load();
    target?.addEventListener('languagechange',load);
    target?.addEventListener('gamedeck-settings-changed',load);
    return()=>{active=false;++sequence;target?.removeEventListener('languagechange',load);target?.removeEventListener('gamedeck-settings-changed',load);};
  },[]);
  return locale;
}
