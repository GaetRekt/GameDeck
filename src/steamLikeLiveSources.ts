import { useEffect, useRef, useState } from 'react';
import { initialInstallSourceIndex } from './steamLikeInstallSelection';
import { tr } from './core/i18n';

/** Render persisted releases immediately, then replace them with a live provider view. */
export function useLiveInstallSources(initial:any[],refresh:any,updateMode:boolean,idx:number,setIdx:any,setStep:any,setSourceConfirmed:any,installable:(s:any)=>boolean){
  const [allSources,setAllSources]=useState<any[]>(initial);
  const [refreshing,setRefreshing]=useState(!!refresh);
  const [note,setNote]=useState('');
  const idxRef=useRef(idx),sourcesRef=useRef(allSources);idxRef.current=idx;sourcesRef.current=allSources;
  useEffect(()=>{
    if(typeof refresh!=='function'){setRefreshing(false);return;}
    let alive=true;
    void Promise.resolve().then(()=>refresh()).then((rows:any)=>{
      if(!alive)return;const next=(Array.isArray(rows)?rows:[]).filter((x:any)=>x&&String(x?.id||'').trim());
      if(!next.length){setNote(tr('Sources live indisponibles · catalogue local conservé','Live sources unavailable · local catalog kept'));return;}
      const ident=(x:any)=>`${String(x?.provider||'')}:${String(x?.id||'')}`;
      const selected=sourcesRef.current[idxRef.current],key=ident(selected);
      const before=new Set(sourcesRef.current.map(ident));
      const keep=next.findIndex((x:any)=>ident(x)===key);
      // Only a list that really changed (new release, or the chosen one gone)
      // re-opens the explicit choice. An identical refresh used to yank the controller
      // from « Appliquer » back to the release list mid-press.
      const changed=keep<0||next.length!==before.size||next.some((x:any)=>!before.has(ident(x)));
      setAllSources(next);
      setIdx(keep>=0?keep:initialInstallSourceIndex(next,0,installable));
      if(changed&&updateMode&&next.length>1){setSourceConfirmed(false);setStep('source');}
      setNote(tr(`${next.length} version${next.length>1?'s':''} à jour`,`${next.length} version${next.length>1?'s':''} up to date`));
    }).catch((error:any)=>{if(!alive)return;if(error?.releaseChoicesBlocked){setAllSources([]);setSourceConfirmed(false);setNote(String(error.message));}else setNote(tr('Sources live indisponibles · catalogue local conservé','Live sources unavailable · local catalog kept'));}).finally(()=>{if(alive)setRefreshing(false);});
    return()=>{alive=false};
  },[refresh]);
  return {allSources,sourcesRefreshing:refreshing,sourcesRefreshNote:note};
}
