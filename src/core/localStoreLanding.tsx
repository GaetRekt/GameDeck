import { useEffect, useState } from 'react';
import type { Card } from './storeTile';

let cached: {at:number;key:string;rows:Card[];installed:Card[]} = {at:0,key:'',rows:[],installed:[]};
/** The local catalogue's first games and the installed ones, for the Selection when the online catalogue does not answer. Two bounded
 * SQLite pages, no remote catalogue import and no offscreen enrichment; nothing is read while `wanted` is false. */
export function useLocalStore(ctx:any,wanted:boolean):{rows:Card[];installed:Card[];loading:boolean} {
  const key=String(ctx.catalogInfo?.synced_at||'')+':'+String(ctx.catalogInfo?.count||0);
  const fresh=cached.key===key && Date.now()-cached.at<30000;
  const [rows,setRows]=useState<Card[]>(fresh?cached.rows:[]),[installed,setInstalled]=useState<Card[]>(fresh?cached.installed:[]);
  const [loading,setLoading]=useState(!fresh);
  useEffect(()=>{
    if(fresh||!wanted)return;
    let alive=true, attempt=0;
    let retry: ReturnType<typeof setTimeout> | undefined;
    const load = () => { void Promise.allSettled([
      ctx.passiveRpc('get_catalog_browse_page',['',0,24,'available',true,'all','all'],15000),
      ctx.passiveRpc('get_catalog_browse_page',['',0,24,'installed',true,'all','all'],15000),
    ]).then(results=>{
      if(!alive)return;
      const read=(index:number)=>{const r=results[index];return r.status==='fulfilled'&&r.value?.ok&&Array.isArray(r.value.items)?r.value.items:[];};
      const cards=read(0),own=read(1);
      const first=results[0];
      const value=first.status==='fulfilled'?first.value:null;
      if (value?.ok) { cached={at:Date.now(),key,rows:cards,installed:own};setRows(cards);setInstalled(own); }
      // Retry only an explicitly preparing LOCAL index. Never retry Discovery or
      // cache an RPC failure as an empty catalogue for the next mount.
      if (!value?.ok && (value?.retryable || value?.index_ready===false) && ++attempt<10) {
        retry=setTimeout(load,3000);return;
      }
      setLoading(false);
    }); };
    load();
    return()=>{alive=false;if(retry)clearTimeout(retry);};
  },[key,wanted]);
  return {rows,installed,loading};
}
