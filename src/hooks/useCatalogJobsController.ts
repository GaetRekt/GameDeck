import { useEffect, useRef } from 'react';
import { useKept } from '../core/keptState';
import { cleanupLegacyGameDeckShortcuts, getCatalogRows, kickDeferredSteamArtwork, refreshCatalogCache, relinkCatalogShortcuts, syncCatalogToSteam } from '../steamCatalog';
import { kickSteamPresentationAutoRepair, seedSteamPresentationAutoRepair } from '../steamCatalogPresentationRepair';
import { gameRunning } from '../core/gameActivity';
import { steamRuntimeIndexRowsCooperative } from '../core/runtime';
import { tr, said } from '../core/i18n';

let terminals: Set<string> | null = null;   // one list for every App drawn at once: a finished job is handled once
const sharedTerminals = () => terminals || (terminals = new Set((()=>{try{return JSON.parse(localStorage.getItem('gamedeck-catalog-terminals-v1')||'[]')}catch{return[]}})()));

export function useCatalogJobsController(opts: any) {
  const {
    view, passiveRpc, actionRpc, setMsg, setCatalog, setSyncProgress,
    settingsRef, refresh, checkGameUpdates,
  } = opts;
  const [metaJob, setMetaJob] = useKept<any>({phase:'idle'});
  const [catalogJobs, setCatalogJobs] = useKept<any>({sync:{phase:'idle'},enrich:{phase:'idle'},metadata:{phase:'idle'}});
  const terminalSeen = useRef<Set<string>>(sharedTerminals());
  const fastReadySeen = useRef('');

  const loadSyncDeltaRows = async (job:any) => {
    const rows:any[]=[];let offset=0;
    do {
      const page=await passiveRpc('catalog_metadata_updates',[offset,512,'sync'],10000);
      const ids=Array.isArray(page?.ids)?page.ids:(((job?.result||{}).steam_changed_ids)||[]);
      if(ids.length){const loaded=await actionRpc('get_catalog_steam_projection',[ids],tr('Entrées Steam modifiées','Changed Steam entries'),30000);if(Array.isArray(loaded))rows.push(...loaded);}
      offset=Number(page?.next_offset||0);if(offset)await new Promise<void>((resolve)=>setTimeout(resolve,25));
    } while(offset);
    return rows;
  };

  const applyMatchedCatalogToSteam = async (st: any) => {
    const currentSettings = settingsRef.current || {};
    if (!currentSettings.steam_catalog_mode) return { synced: 0, failed: 0 };
    const ids = new Set<string>((st?.updated_ids || []).map((x:any)=>String(x))); let offset=0;
    do {
      const page=await passiveRpc('catalog_metadata_updates',[offset,512],10000);
      for(const id of (page?.ids||[]))ids.add(String(id));
      offset=Number(page?.next_offset||0); if(offset)await new Promise<void>((resolve)=>setTimeout(resolve,0));
    } while(offset);
    if (!ids.size) return { synced: 0, failed: 0 };
    const loaded=await actionRpc('get_catalog_steam_projection',[Array.from(ids)],tr('Entrées Steam des jeux associés','Steam entries of the linked games'),30000);
    const rows=Array.isArray(loaded)?loaded:[];
    const targets = rows.filter((g: any) => ids.has(String(g.id)) && Number(g.steam_appid || 0) > 0);
    if (!targets.length) return { synced: 0, failed: 0 };
    setSyncProgress(tr(`Application des noms et images 0/${targets.length}`,`Applying names and images 0/${targets.length}`));
    const sr = await syncCatalogToSteam(targets, currentSettings.catalog_artwork !== false, (n, total) =>
      setSyncProgress(tr(`Application des noms et images ${n}/${total}`,`Applying names and images ${n}/${total}`)), true, true, false,
    );
    setSyncProgress('');
    return sr;
  };

  const runAutoMetadata = async (force:boolean=false) => {
    fastReadySeen.current='';
    try {
      const seed=await steamRuntimeIndexRowsCooperative();
      if(seed.length) await passiveRpc('seed_steam_runtime_index',[seed],12000);
    } catch {}
    const r = await actionRpc('start_catalog_auto_match', [0, force], tr('Association automatique avec Steam','Linking with Steam automatically'), 10000);
    if (!r?.ok && !r?.job) return setMsg(said.error(r?.error || tr('Échec','Failed')));
    setMetaJob(r?.job || {});
    setCatalogJobs((prev:any)=>({...prev,metadata:r?.job||prev.metadata||{}}));
    setMsg(r?.job?.phase==='running' ? tr('Association des titres/images Steam lancée en arrière-plan…','Steam title/image matching started in the background…') : tr('Association Steam déjà en cours…','Steam matching already running…'));
  };

  const doCatalogSync = async () => {
    setMsg(tr('Démarrage de la synchronisation catalogue…','Starting the catalog sync…'));
    const r = await actionRpc('start_catalog_sync_job', [], tr('Synchronisation du catalogue','Syncing the catalog'), 10000);
    if (!r?.ok) return setMsg(said.error(r?.error || tr('Échec','Failed')));
    setCatalogJobs((prev:any)=>({...prev,sync:r.job||prev.sync||{}}));
    setMsg(r?.already ? tr('Synchronisation catalogue déjà en cours…','Catalog sync already running…') : tr('Synchronisation catalogue lancée en arrière-plan…','Catalog sync started in the background…'));
  };

  useEffect(() => {
    let alive=true; let t:any;
    const loop=async()=>{
      const hidden=typeof document!=='undefined'&&document.visibilityState==='hidden';
      let busy=false;  // 1 s while a job runs; at rest 5 s, 12 s when hidden or while a game runs
      try{
        const r=await passiveRpc('get_catalog_jobs',[],5000);
        if(!alive)return;
        if(r?.ok){
          seedSteamPresentationAutoRepair(getCatalogRows());kickSteamPresentationAutoRepair();kickDeferredSteamArtwork();
          setCatalogJobs(r); setMetaJob(r.metadata||{});
          const meta=r.metadata||{}, fastKey=meta.fast_ready?`${meta.started_at||''}:${meta.fast_ready_at||''}`:'';
          if(fastKey && fastReadySeen.current!==fastKey){
            fastReadySeen.current=fastKey;
            // Avoid reloading a 10k+ catalogue into React while Steam Big Picture is already busy.
            if(Number(meta.updated_count||0)<=256){const fastRows=await refreshCatalogCache();if(Array.isArray(fastRows))setCatalog(fastRows);}
            if(!hidden&&view==='catalog')setMsg(said.ok(tr(`Association locale prête · ${Number(meta.local_matched||0)} ${(Number(meta.local_matched||0))>1?'correspondances immédiates':'correspondance immédiate'} · enrichissement réseau en arrière-plan`,`Local matching ready · ${Number(meta.local_matched||0)} immediate ${(Number(meta.local_matched||0))>1?'matches':'match'} · network details in the background`)));
          }
          const jobs:[string,any][]=[['sync',r.sync||{}],['enrich',r.enrich||{}],['metadata',r.metadata||{}]];
          for(const [kind,job] of jobs){
            const phase=String(job?.phase||'idle');
            const stamp=String(job?.finished_at||job?.started_at||job?.updated_at||'');
            const key=`${kind}:${phase}:${stamp}`;
            const activePhases=kind==='metadata'?['starting','running','rate_limited']:['starting','syncing','providers','merge','catalog','updates','running'];
            const terminalPhases=kind==='metadata'?['done','cancelled','rate_limit_stop','error']:['done','error'];
            if(activePhases.includes(phase)){
              busy=true;
              // A new active job has a new timestamp/key; keep prior terminal acknowledgements
              // persisted so returning to the plugin never reapplies an already-finished job.
            }else if(terminalPhases.includes(phase)&&!terminalSeen.current.has(key)){
              terminalSeen.current.add(key);
              if(kind==='sync'){
                if(phase==='done'){
                  const rows=await refreshCatalogCache();
                  if(Array.isArray(rows)){
                    setCatalog(rows);
                    if(settingsRef.current?.steam_catalog_mode){
                      const steamBase=await loadSyncDeltaRows(job);
                      const eligibleSteamRows=steamBase.filter((g:any)=>(!g?.stale || !!g?.installed || !!g?.adopted_shortcut) && (!g?.identity_unreliable || !!g?.installed || !!g?.adopted_shortcut));
                      const delta=null as Set<string>|null;
                      const steamRows=eligibleSteamRows.filter((g:any)=>(delta===null || delta.has(String(g.id))));
                      let sr:any={synced:0,failed:0};
                      if(steamRows.length){
                        setSyncProgress(`Steam Δ 0/${steamRows.length}`);
                        sr=await syncCatalogToSteam(steamRows,settingsRef.current?.catalog_artwork!==false,(n,total)=>setSyncProgress(`Steam Δ ${n}/${total}`),false,false,false);
                      }
                      const legacy=await cleanupLegacyGameDeckShortcuts(rows);
                      setSyncProgress('');
                      if(!hidden&&view==='catalog')setMsg(said.ok(tr(`Catalogue ${rows.length} ${rows.length>1?'jeux':'jeu'} · Steam Δ ${steamRows.length}/${eligibleSteamRows.length} · ${sr.synced||0} OK / ${sr.failed||0} ${(sr.failed||0)>1?'échecs':'échec'} · ${(sr.cleaned||0)+(legacy?.removed||0)} ${((sr.cleaned||0)+(legacy?.removed||0))>1?'anciens raccourcis nettoyés':'ancien raccourci nettoyé'}`,`Catalog ${rows.length} ${rows.length>1?'games':'game'} · Steam Δ ${steamRows.length}/${eligibleSteamRows.length} · ${sr.synced||0} OK / ${sr.failed||0} failed · ${(sr.cleaned||0)+(legacy?.removed||0)} old ${((sr.cleaned||0)+(legacy?.removed||0))>1?'shortcuts':'shortcut'} cleaned`)));
                    }else{void relinkCatalogShortcuts(rows);if(!hidden&&view==='catalog')setMsg(said.ok(tr(`Catalogue ${rows.length} ${rows.length>1?'jeux':'jeu'} synchronisé · mode Steam désactivé`,`Catalog ${rows.length} ${rows.length>1?'games':'game'} synced · Steam mode off`)));}
                  }else{
                    const result=job?.result||{};
                    if(!hidden&&view==='catalog')setMsg(said.ok(tr(`Synchronisation catalogue terminée · ${Number(result.games||result.count||0)} ${(Number(result.games||result.count||0))>1?'jeux':'jeu'}`,`Catalog sync done · ${Number(result.games||result.count||0)} ${(Number(result.games||result.count||0))>1?'games':'game'}`)));
                  }
                  await refresh();
                  await checkGameUpdates();
                }else if(!hidden&&view==='catalog')setMsg(said.error(tr('Synchronisation catalogue · ','Catalog sync · '))+String(job?.error||tr('Échec','Failed')));
              }else if(kind==='enrich'){
                if(phase==='done'){
                  if(!hidden&&view==='catalog')setMsg(said.ok(tr(`Fiches du Magasin Steam lues · ${Number(job?.enriched||0)} ${(Number(job?.enriched||0))>1?'enrichis':'enrichi'} · ${Number(job?.failed||0)} ${(Number(job?.failed||0))>1?'échecs':'échec'}`,`Steam Store pages read · ${Number(job?.enriched||0)} filled in · ${Number(job?.failed||0)} failed`)));
                  await refresh();
                } else if(!hidden&&view==='catalog')setMsg(said.error(tr('Fiches du Magasin Steam · ','Steam Store pages · '))+String(job?.error||tr('Échec','Failed')));
              }else{
                const sr=await applyMatchedCatalogToSteam(job);
                const head=phase==='cancelled'?tr('■ Association interrompue','■ Matching stopped'):phase==='rate_limit_stop'?tr('⏸ Steam limite encore les requêtes — relancer plus tard','⏸ Steam is still limiting requests — run it again later'):phase==='error'?said.error(tr('Association Steam','Steam matching')):said.ok(tr('Association terminée','Matching done'));
                if(!hidden&&view==='catalog')setMsg(tr(`${head} : ${Number(job?.matched||0)} auto · ${Number(job?.artwork||0)} images · ${Number(job?.review||0)} à vérifier · Steam ${Number(sr?.synced||0)} ${(Number(sr?.synced||0))>1?'appliqués':'appliqué'}`,`${head}: ${Number(job?.matched||0)} auto · ${Number(job?.artwork||0)} images · ${Number(job?.review||0)} to check · Steam ${Number(sr?.synced||0)} applied`));
                await refresh();
              }
              try{localStorage.setItem('gamedeck-catalog-terminals-v1',JSON.stringify(Array.from(terminalSeen.current).slice(-32)));}catch{}
            }
          }
        }
      }catch{}
      if(alive)t=setTimeout(loop,busy?1000:hidden||gameRunning()?12000:5000);
    };
    void loop();
    return()=>{alive=false;clearTimeout(t);};
  },[view]);

  const catalogSyncJob=catalogJobs?.sync||{};
  const catalogEnrichJob=catalogJobs?.enrich||{};
  const catalogSyncActive=['starting','syncing','providers','merge','catalog','updates'].includes(String(catalogSyncJob?.phase||''));
  const catalogEnrichActive=['starting','running'].includes(String(catalogEnrichJob?.phase||''));
  const catalogMetadataActive=['starting','running','rate_limited'].includes(String(metaJob?.phase||''));
  const catalogMetadataVisible=['starting','running','rate_limited','rate_limit_stop'].includes(String(metaJob?.phase||'')) || String(metaJob?.phase||'')==='interrupted';

  return {
    metaJob, setMetaJob, catalogJobs, setCatalogJobs,
    runAutoMetadata, doCatalogSync,
    catalogSyncJob, catalogEnrichJob, catalogSyncActive, catalogEnrichActive,
    catalogMetadataActive, catalogMetadataVisible,
  };
}
