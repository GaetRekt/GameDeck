import { useEffect, useRef, useState } from 'react';
import { socketCallable as callable } from './core/socketText';
import { refreshCatalogCache, syncCatalogShortcut } from './steamCatalog';
import { Feed, Transfer, primaryAction } from './steamDownloadsModel';
import { sanitizeFrontendError } from './core/frontendError';
import { TRANSFER_EVENT, pollInterval, pushedFeed } from './core/transferPush';
import { createCoalescedPoller } from './core/coalescedPoller';
import { tr, said } from './core/i18n';

const rpc=(n:string)=>callable<any,any>(n);

export function useSteamDownloadsRuntime(){
  const [feed,setFeed]=useState<Feed>({items:[],total_speed:0,count:0});
  const [history,setHistory]=useState<number[]>([]);
  const [busy,setBusy]=useState<Record<string,boolean>>({});
  const [messages,setMessages]=useState<Record<string,string>>({});
  const alive=useRef(true);
  const pendingActions=useRef(new Set<string>());
  const feedSignature=useRef('');
  const lastHistoryAt=useRef(0), refreshSequence=useRef(0);

  // A feed pushed by the backend (< 2.5 s old) replaces the RPC.
  const refresh=async(pushed:any=null)=>{
    if(!alive.current)return null;
    const sequence=++refreshSequence.current;
    try{
      const x=(pushed||pushedFeed()||await rpc('get_steam_downloads_feed')())||{};
      if(!alive.current||sequence!==refreshSequence.current)return x;
      setFeed(x);
      const now=Date.now();
      if(now-lastHistoryAt.current>=1000){lastHistoryAt.current=now;setHistory(h=>[...h,Number(x.total_speed||0)].slice(-48));}
      const sig=(Array.isArray(x.items)?x.items:[]).map((it:any)=>{const shown=String(it.status||'')==='installing'?Number(it.install_progress||0):Number(it.progress||0);return `${it.id}:${it.status}:${Math.round(shown*10)}`;}).join('|');
      if(sig!==feedSignature.current){feedSignature.current=sig;if(!pushed)try{window.dispatchEvent(new CustomEvent('gamedeck-transfer-changed',{detail:{count:Number(x.count||0)}}));}catch{}}
      return x;
    }catch{return null;}
  };
  const setBusyFor=(id:string,value:boolean)=>{if(alive.current)setBusy(x=>({...x,[id]:value}));};
  const setMessage=(id:string,value:string)=>{if(alive.current)setMessages(x=>({...x,[id]:value}));};
  const once=async(item:Transfer,work:()=>Promise<any>)=>{
    if(!alive.current||pendingActions.current.has(item.id))return;
    pendingActions.current.add(item.id);try{return await work();}finally{pendingActions.current.delete(item.id);}
  };

  const runRpc=async(item:Transfer,name:string,...args:any[])=>{
    setBusyFor(item.id,true); setMessage(item.id,'');
    try{
      const r=await rpc(name)(...args);
      if(!r?.ok&&!r?.installing&&!r?.awaiting_finalize&&!r?.needs_selection) setMessage(item.id,said.error(r?.error||tr('Échec','Failed')));
      return r;
    }catch(e:any){ setMessage(item.id,said.error(sanitizeFrontendError(e))); return null; }
    finally{ setBusyFor(item.id,false); await refresh(); }
  };

  const syncInstalled=async(item:Transfer)=>{
    if(!item.catalog_id)return;
    const fresh=await rpc('get_catalog_entry')(item.catalog_id);
    if(fresh)await syncCatalogShortcut(fresh,true);
    await refreshCatalogCache();
  };

  const installReady=async(item:Transfer)=>{
    setBusyFor(item.id,true); setMessage(item.id,'');
    try{
      const a=await rpc('analyze_torrent_job')(item.id);
      if(!a?.ok){setMessage(item.id,said.error(a?.error||tr('Analyse impossible','Analysis failed')));return;}
      const rec=a?.analysis?.recommended;
      if(!rec){setMessage(item.id,tr('Sélection manuelle requise dans Catalogue › Téléchargements','Manual selection required in Catalog › Downloads'));return;}
      const r=await rpc('install_torrent_job')(item.id,rec.relative||'',rec.runner||'auto','');
      if(r?.installing)setMessage(item.id,'');
      else if(r?.awaiting_finalize||r?.manual_finalize)setMessage(item.id,tr('Installateur lancé · finalisation requise','Installer launched · finalization required'));
      else if(r?.needs_selection)setMessage(item.id,tr('Sélection manuelle requise','Manual selection required'));
      else if(r?.ok&&r?.game){ await syncInstalled(item); setMessage(item.id,tr('Installation terminée','Install complete')); }
      else setMessage(item.id,said.error(r?.error||tr('Installation impossible','Install failed')));
    }catch(e:any){ setMessage(item.id,said.error(sanitizeFrontendError(e))); }
    finally{ setBusyFor(item.id,false); await refresh(); }
  };

  const runPrimary=async(item:Transfer)=>once(item,async()=>{
    const action=primaryAction(item); if(!action)return;
    if(action.kind==='pause')return void await runRpc(item,'pause_torrent_job',item.id);
    if(action.kind==='resume')return void await runRpc(item,'resume_torrent_job',item.id);
    if(action.kind==='install')return void await installReady(item);
    if(action.kind==='finalize'){
      const r=await runRpc(item,'finalize_torrent_job',item.id,'','');
      if(r?.ok&&r?.game)await syncInstalled(item);
    }
  });
  const cancelItem=async(item:Transfer)=>once(item,async()=>{
    if(item.kind==='torrent'||item.kind==='direct')await runRpc(item,'cancel_torrent_job',item.id,true);
    else await runRpc(item,'cancel_download',item.id);
  });

  useEffect(()=>{
    alive.current=true; let pushTimer:any=null,queuedFeed:any=null;
    // Single-flight safety poll: one timer, one in-flight refresh, one queued wake.
    const poller=createCoalescedPoller(async()=>{
      if(typeof document!=='undefined'&&document.visibilityState==='hidden')return 8000;
      const current=await refresh();
      return pollInterval(Number(current?.count||0)>0?900:2500);
    },75);
    // Pushed feeds coalesce to 120 ms; polling is only a safety net.
    const onPush=(e:any)=>{const incoming=e?.detail?.pushed?e.detail.feed:null;
      if(!incoming||!alive.current)return;queuedFeed=incoming;
      if(pushTimer!==null)return;
      pushTimer=setTimeout(()=>{pushTimer=null;const latest=queuedFeed;queuedFeed=null;if(latest&&alive.current)void refresh(latest);},120);
    };
    window.addEventListener(TRANSFER_EVENT,onPush);
    poller.start();
    return()=>{alive.current=false;refreshSequence.current++;poller.stop();clearTimeout(pushTimer);queuedFeed=null;window.removeEventListener(TRANSFER_EVENT,onPush);};
  },[]);

  return {feed,history,busy,messages,runPrimary,cancelItem};
}
