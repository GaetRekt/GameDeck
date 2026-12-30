import { useEffect, useRef, useState } from 'react';
import { rpc } from '../steamCatalogState';
import { invalidateSheetMetadata, loadSheetMetadata, sheetMetadataAlias } from './gameSheetMetadata';
import { readSteamLanguage, readStoreCountry, storeCountryKnown } from './steamLanguage';
import { tr } from './i18n';
import { loadLocalizedSheet, localizedSheetKnown, invalidateLocalizedSheet } from './localizedSheetMetadata';

/** What a change of the catalogue says that changes nothing on an open sheet: the consoles found, a shortcut's number, a
 * Steam install linked, the facts the sheet asked for by itself. */
const ELSEWHERE=new Set(['platforms','steam-appid-fast-path','steam-native-link','auto-metadata']);
/** Whether a `gamedeck-catalog-changed` event concerns the sheet of the game `id`: an event that names no game does. */
export function concernsSheet(detail:any,id:string):boolean {
  if(ELSEWHERE.has(String(detail?.reason||'')))return false;
  const other=String(detail?.id||'');
  return !other||!id||other===id;
}
const SAME_CHANGE_MS=30000;   // the catalogue read again after this game's own change says the same change

export function useGameSheetMetadata(game:any,discoveryProvided=false) {
  const alias=sheetMetadataAlias(game),aid=Number(game?.store_appid||0);
  const [result,setResult]=useState<{alias:string;presentation:any;state:string;localized:any;language:string}>({alias:'',presentation:{},state:'unavailable',localized:{},language:''});
  const gameId=useRef('');gameId.current=String(game?.id||'');
  useEffect(()=>{
    let alive=true,sequence=0,own=0;
    const load=async()=>{
      // the plugin's own language rule: French when Steam is in French, English for any other language (the sheet's words,
      // its description and its dates in one language)
      const token=++sequence,language=(await readSteamLanguage())==='french'?'french':'english';
      if(!alive||token!==sequence)return;
      if(!alias){setResult({alias,presentation:{},state:'unavailable',localized:{},language});return;}
      const call=(method:string,...args:any[])=>rpc(method)(...args);
      const steam=readStoreCountry().then((cc)=>loadLocalizedSheet(aid,language,call,cc)).then((localized)=>{
        // Steam's words do not wait for the other sources' pictures
        if(!discoveryProvided&&alive&&token===sequence)setResult((was)=>({...(was.alias===alias?was:{alias,presentation:{},state:'loading'}),localized,language}));
        return localized;});
      const [base,localized]=await Promise.all([discoveryProvided?Promise.resolve({presentation:{},state:'available'}):loadSheetMetadata(alias,aid,call),steam]);
      if(alive&&token===sequence)setResult({alias,...base,localized,language});
    };
    const changed=(event:Event)=>{
      if(event.type==='gamedeck-catalog-changed'){
        const detail=(event as CustomEvent).detail;
        if(!concernsSheet(detail,gameId.current)||!detail?.id&&Date.now()-own<SAME_CHANGE_MS)return;
        if(detail?.id)own=Date.now();
      }
      invalidateSheetMetadata(event);invalidateLocalizedSheet(event);setResult(previous=>event.type==='gamedeck-catalog-changed'&&previous.alias===alias?{...previous,state:'loading'}:{alias,presentation:{},state:'loading',localized:{},language:''});void load();};
    const target=typeof window==='undefined'?null:window;
    void load();target?.addEventListener?.('gamedeck-catalog-changed',changed);target?.addEventListener?.('languagechange',changed);target?.addEventListener?.('gamedeck-settings-changed',changed);
    return()=>{alive=false;++sequence;target?.removeEventListener?.('gamedeck-catalog-changed',changed);target?.removeEventListener?.('languagechange',changed);target?.removeEventListener?.('gamedeck-settings-changed',changed);};
  },[alias,aid,discoveryProvided]);
  // The language is the plugin's from the first drawing: a sheet drawn without it was written in English, then again in French
  const mine=tr('french','english'),shown=result.alias===alias?{...result,language:result.language||mine}
    :{alias,presentation:{},state:alias?'loading':'unavailable',localized:localizedSheetKnown(aid,mine,storeCountryKnown()) as any,language:mine};
  /** `settled`: Steam's store said what it has of the game, or has nothing to say. */
  return {...shown,settled:!alias||!(aid>0&&aid<0x80000000)||shown.localized?.ok!==undefined};
}
