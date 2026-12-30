import {PanelSectionRow} from '@decky/ui';
import {sanitizeFrontendError} from './frontendError';
import {useEffect,useRef,useState} from 'react';
import {tr, said } from './i18n';

/** Public HTTP only: private contracts must be freshly resolved from the game sheet. */
export function DirectRetryControl({row,ButtonItem,actionRpc,refresh,beforeStart,setMsg}:any){
 const [busy,setBusy]=useState(false),running=useRef(false),alive=useRef(true);
 useEffect(()=>{alive.current=true;return()=>{alive.current=false;};},[]);
 if(row?.type!=='direct'||row?.status!=='error'||row?.direct_resume_requires_source||!Array.isArray(row?.direct_parts)||!row.direct_parts.length)return null;
 const retry=async()=>{
  if(running.current)return;running.current=true;setBusy(true);beforeStart?.();
  try{
   setMsg(tr('Reprise du téléchargement…','Resuming the download…'));
   const r=await actionRpc('retry_direct_job',[row.id],tr('Reprise du téléchargement','Resuming the download'),30000);
   if(!alive.current)return;
   setMsg(r?.ok?'':said.error(r?.error||tr('Reprise impossible','Resume failed')));
   await refresh();
  }catch(e){if(alive.current)setMsg(said.error(sanitizeFrontendError(e)));}
  finally{running.current=false;if(alive.current)setBusy(false);}
 };
 return <PanelSectionRow><ButtonItem data-gd-direct-retry={row.id} layout="below" aria-disabled={busy||undefined} aria-busy={busy||undefined}
  description={tr('Relance la même méthode publique et conserve les volumes déjà validés. Aucun changement de source.','Runs the same public method again and keeps the volumes already checked. No source change.')}
  onClick={()=>{if(!running.current)void retry();}}>{busy?tr('Relance…','Retrying…'):tr('Réessayer le téléchargement','Retry the download')}</ButtonItem></PanelSectionRow>;
}
