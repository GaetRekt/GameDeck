import {useEffect,useRef,useState} from 'react';
import {SettingsControl} from './settingsControl';
import {orphansQuestion,orphansResult,orphansRow,type Orphan} from './stagingOrphanText';
import {tr} from './i18n';
import { confirmDestructive } from './destructiveConfirm';

/**
 * Download folders no transfer holds any more: a row of the Storage screen, shown only when there are
 * some. Nothing is removed before the player confirms the list; what a transfer took back meanwhile is kept.
 */
let inFlight:Promise<any>|null=null,carried='';

export function StagingOrphans({passiveRpc,actionRpc,bytes,setMsg,Row}:any){
  const [found,setFound]=useState<{items:Orphan[];bytes:number}|null>(null),alive=useRef(true);
  const load=async()=>{
    const r=await Promise.resolve(passiveRpc('get_staging_orphans',[],20000)).catch(()=>null);
    if(alive.current)setFound(r?.ok&&Array.isArray(r.items)&&r.items.length?{items:r.items,bytes:Number(r.bytes)||0}:null);
  };
  // The confirmation can make Decky unmount the panel: the page that comes back waits for the removal still running
  // and shows its result, which the page that asked for it can no longer show.
  useEffect(()=>{alive.current=true;void (async()=>{
    if(inFlight)await inFlight.catch(()=>null);
    if(carried&&alive.current){setMsg(carried);carried='';}
    await load();
  })();return()=>{alive.current=false;};},[]);
  if(!found)return null;
  const clean=async()=>{
    if(!await confirmDestructive(tr('Téléchargements abandonnés','Abandoned downloads'),orphansQuestion(found.items,bytes),tr('Supprimer','Delete')))return;
    const asked=inFlight=Promise.resolve(actionRpc('clean_staging_orphans',[found.items.map(o=>o.name)],tr('Nettoyage','Cleaning up'),120000));
    const text=orphansResult(await asked.catch(()=>null),bytes);
    if(inFlight===asked)inFlight=null;
    if(alive.current){setMsg(text);await load();}else carried=text;
  };
  return <Row><SettingsControl layout="below" onClick={clean} description={orphansRow(found.items.length)}>
    {tr('Téléchargements abandonnés · ','Abandoned downloads · ')}{bytes(found.bytes)}</SettingsControl></Row>;
}
