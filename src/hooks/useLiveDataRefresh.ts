import { useEffect, useRef } from 'react';
import { isManagedDirectChild, notificationEvent, transferToastBody } from '../core/notificationPolicy';
import { transferJobNotification } from '../core/transferNotifications';
import { replayTransferStates, saveLiveReplay } from '../core/liveStateReplay';
import { projectCatalogUpdates, replaceGameUpdates } from '../core/gameUpdateStore';
import { backgroundNotifierActive } from '../core/backgroundNotifier';
import { activeTransfers } from '../core/transferActivity';
import { tr, said } from '../core/i18n';

/** Snapshot refresh lane for App.
 * Keeps last-known-good values and transfer transition notifications isolated from timers.
 */
export function useLiveDataRefresh(ctx: any) {
  const {
    view, settings, status, backendDiag, providers, compat, catalogInfo, catalog, catalogProviders,
    storage, am, controllerState, operations, library, downloads, torrentJobs, logs,
    setBackendDiag, setStatus, setProviders, setCompat, setSettings, setCatalogInfo, setCatalog,
    setCatalogProviders, setStorage, setAm, setControllerState, setOperations, setLibrary,
    setDownloads, setTorrentJobs, setTransfersReady, setLogs, setDeps, setQUrl, setQUser,
    actionRpc, passiveRpc, deliverEvent, msgAt, setMsgRaw,
  } = ctx;

  const previousTransferStates = useRef<Record<string,string>>(replayTransferStates());
  const libraryRef = useRef<any[]>([]);
  const downloadsRef = useRef<any[]>([]);
  const torrentJobsRef = useRef<any[]>([]);
  const logsRef = useRef<any[]>([]);
  const qbitLoaded = useRef(false);
  const lastLibraryReadAt = useRef(0);
  // The panel opened while the backend was starting (after an update) kept
  // « backend ? » until another screen was chosen: the full state is only read on a change of screen. Read again every
  // 4 s while the backend has no version or says it is starting, one minute at most.
  const startupRetries = useRef(0), startupTimer = useRef<any>(null);
  useEffect(() => () => clearTimeout(startupTimer.current), []);

  useEffect(() => { libraryRef.current = library || []; }, [library]);
  useEffect(() => { downloadsRef.current = downloads || []; }, [downloads]);
  useEffect(() => { torrentJobsRef.current = torrentJobs || []; }, [torrentJobs]);
  useEffect(() => { logsRef.current = logs || []; }, [logs]);

  const loadDependencies = async (visibleError=true) => {
    setDeps((prev:any)=>({...prev,loading:true,error:''}));
    const r = visibleError
      ? await actionRpc('get_dependency_status', [], tr('Lecture des outils','Reading the tools'), 15000)
      : await passiveRpc('get_dependency_status', [], 15000).catch((e:any)=>({ok:false,rpc_error:true,error:String(e?.message||e)}));
    if(r?.rpc_error || r?.ok===false){
      const error=String(r?.error||tr('Dépendances indisponibles','Dependencies unavailable'));
      setDeps((prev:any)=>({...prev,loading:false,error}));
      return r;
    }
    setDeps({...r,loading:false,error:''});
    return r;
  };

  const refreshLive = async () => {
    const now=Date.now(), readLibrary=view==='library'||view.startsWith('game:')||now-lastLibraryReadAt.current>=12000;
    if(readLibrary)lastLibraryReadAt.current=now;
    const results=await Promise.allSettled([
      readLibrary?passiveRpc('get_library',[],8000):Promise.resolve(libraryRef.current), passiveRpc('get_downloads',[],8000), passiveRpc('get_torrent_jobs',[],8000), view==='logs'?passiveRpc('get_logs',[],8000):Promise.resolve(logsRef.current),
      // Availability hits are consumed (and announced) by the background notifier.
      backgroundNotifierActive() ? Promise.resolve({items:[]}) : passiveRpc('consume_catalog_availability_hits',[],5000),
    ]);
    const pick=(i:number,fallback:any)=>results[i]?.status==='fulfilled'?(results[i] as PromiseFulfilledResult<any>).value:fallback;
    const l=pick(0,libraryRef.current), d=pick(1,downloadsRef.current), tj=pick(2,torrentJobsRef.current), g=pick(3,logsRef.current);
    if(readLibrary){libraryRef.current = l || [];setLibrary(libraryRef.current);}
    const nextStates:Record<string,string>={};
    for(const x of (d||[])){
      const key='d:'+x.id, state=String(x.status||''); nextStates[key]=state;
      const prev=previousTransferStates.current[key];
      if(prev&&prev!==state&&['complete','error'].includes(state)&&!isManagedDirectChild(x,tj||[])){
        const bad=state==='error';
        // A transfer error is actionable but not safety-critical: respect DND while a game runs.
        deliverEvent(notificationEvent(bad?'download-error':'download-complete',{...x,body:transferToastBody(x,tr('Catalogue','Catalog'),bad)}));
      }
    }
    for(const x of (tj||[])){
      const key='t:'+x.id, state=String(x.status||''); nextStates[key]=state;
      const change=transferJobNotification(previousTransferStates.current[key],x);
      if(change)deliverEvent(notificationEvent(change.code,{...x,body:transferToastBody(x,tr('Catalogue','Catalog'),change.bad)}));
    }
    previousTransferStates.current=nextStates;
    saveLiveReplay(d||[],tj||[]);
    const watchHits=pick(4,{items:[]});
    for(const hit of (watchHits?.items||[])) deliverEvent(notificationEvent('availability',{...hit,body:String(hit?.title||`Steam App ${hit?.steam_appid||''}`)}));
    downloadsRef.current = (d || []).filter((x: any) => !['complete', 'cancelled', 'error'].includes(x.status));
    torrentJobsRef.current = tj || [];
    logsRef.current = g || [];
    setDownloads(downloadsRef.current); setTorrentJobs(torrentJobsRef.current); setLogs(logsRef.current);
    if(results[1]?.status==='fulfilled'&&results[2]?.status==='fulfilled')setTransfersReady?.(true);
    const failed=results.filter(x=>x.status==='rejected').length;
    if(failed && Date.now()-msgAt.current>2000)setMsgRaw(said.warn(tr(`${failed} ${failed>1?'flux live indisponibles':'flux live indisponible'} · les autres restent actifs`,`${failed} ${failed>1?'live feeds unavailable':'live feed unavailable'} · the others stay active`)));
    return activeTransfers(d || [], tj || []);
  };

  const refresh = async () => {
    const names=['bootstrap','status','sources','compat','settings','catalog-info','catalog-preview','storage','aria2','controller','operations','game-updates'];
    const results=await Promise.allSettled([
      passiveRpc('get_backend_diagnostic',[],5000), passiveRpc('get_status',[],5000), passiveRpc('get_providers'), passiveRpc('get_compatibility_tools'), passiveRpc('get_settings'),
      passiveRpc('get_catalog_info'), passiveRpc('get_catalog_overview',[20]), passiveRpc('get_storage_roots'),
      passiveRpc('aria2_manager_status'), passiveRpc('get_controller_state'), passiveRpc('get_operation_center'), passiveRpc('get_catalog_updates',[],12000),
    ]);
    const pick=(i:number,fallback:any)=>results[i]?.status==='fulfilled'?(results[i] as PromiseFulfilledResult<any>).value:fallback;
    const bd=pick(0,backendDiag||null), s0=pick(1,status||{}), p0=pick(2,providers||[]), c0=pick(3,compat||[]), st0=pick(4,settings||{}), ci=pick(5,catalogInfo||{}), cat=pick(6,{rows:catalog||[],providers:catalogProviders||[]}), sr=pick(7,storage||[]), ar=pick(8,am), cs=pick(9,controllerState||{}), op=pick(10,operations||{items:[]});
    if(results[11]?.status==='fulfilled'){const updates=pick(11,[]);replaceGameUpdates(Array.isArray(updates)?updates:(updates?.items||[]));}
    const starting=!s0?.version||s0?.backend_ready===false;
    if(!starting)startupRetries.current=0;
    else if(startupRetries.current<15){startupRetries.current++;clearTimeout(startupTimer.current);startupTimer.current=setTimeout(()=>{void refresh();},4000);}
    setBackendDiag(bd||null); setStatus(s0||{}); setProviders(p0||[]); setCompat(c0||[]); setSettings(st0||{}); setCatalogInfo(ci||{});
    setCatalog(projectCatalogUpdates(cat?.rows||[])); setCatalogProviders(cat?.providers||[]); setStorage(sr||[]); setAm(ar||null); setControllerState(cs||{}); setOperations(op||{items:[]});
    if (st0?.qbittorrent && !qbitLoaded.current) { qbitLoaded.current=true; setQUrl(st0.qbittorrent.url||'http://127.0.0.1:8080'); setQUser(st0.qbittorrent.username||''); }
    const failed=results.map((x,i)=>x.status==='rejected'&&!(starting&&names[i]==='settings')?names[i]:'').filter(Boolean);
    if(failed.length && Date.now()-msgAt.current>1500)setMsgRaw(said.warn(tr(`${failed.length>1?'Sous-systèmes indisponibles':'Sous-système indisponible'} : ${failed.join(', ')} · le reste du Catalogue reste utilisable`,`${failed.length>1?'Subsystems unavailable':'Subsystem unavailable'}: ${failed.join(', ')} · the rest of the Catalog stays usable`)));
    await refreshLive();
  };

  return { loadDependencies, refreshLive, refresh };
}
