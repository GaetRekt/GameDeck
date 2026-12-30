import { useEffect, useRef } from 'react';
import { resumeDeadline, resumeTimerWasLate } from '../core/resumeWatch';
import { useResumeRecovery } from './useResumeRecovery'; import { createCoalescedPoller } from '../core/coalescedPoller';
import { gameRunning, onGameActivity } from '../core/gameActivity'; import { subscribeTransferChanges } from '../core/transferPush'; import { tr } from '../core/i18n';

const IN_GAME_MS = 60000;   // under a game, one read a minute while nothing runs: a transfer's push and the game's end wake the lanes
/** Timer/visibility lane for App. It schedules RPC refreshes but never owns snapshot merge logic. */
export function useViewPollers(ctx: any, runtime: any) {
  const { view, settings, setControllerState, setOperations, setQm, setQmError, setDeps, passiveRpc, setMsg, setMsgRaw, msgAt, replaceView } = ctx;
  const dependencyTerminalSeen = useRef<Set<string>>(new Set());
  const wizardPrompted = useRef(false);
  const lastFullRefreshAt = useRef(0);
  const runtimeRef = useRef(runtime);
  useEffect(() => { runtimeRef.current = runtime; });
  const { recoverAfterResume, isVisible, getVisibilityEpoch } = useResumeRecovery(passiveRpc, runtimeRef);

  useEffect(() => {
    const fastTab = ['home','catalog-discovery','catalog-alternative','catalog','downloads','library'].includes(view)||view.startsWith('game:')||view.startsWith('torrent:');
    if (!fastTab || Date.now()-lastFullRefreshAt.current>=12000) { lastFullRefreshAt.current=Date.now(); void runtime.refresh(); }
    if (Date.now() - msgAt.current > 800) setMsgRaw('');
  }, [view]);

  useEffect(() => {
    let alive = true, timer: any, expectedAt = 0, epochAtSchedule = getVisibilityEpoch(), running = false, lastRun = 0;
    const schedule = (delay: number) => {
      clearTimeout(timer); expectedAt = resumeDeadline(Date.now(), delay);
      epochAtSchedule = getVisibilityEpoch();
      timer = setTimeout(loop, delay);
    };
    const loop = async () => { if (running) return; running = true; try { await tick(); } catch { if (alive) schedule(15000); } finally { running = false; lastRun = Date.now(); } };   // a throw keeps the lane alive
    const tick = async () => {
      if (resumeTimerWasLate({
        now: Date.now(), expectedAt, visibleNow: isVisible(),
        visibilityEpochNow: getVisibilityEpoch(), visibilityEpochAtSchedule: epochAtSchedule,
      })) await recoverAfterResume();
      if (!isVisible()) { if (alive) schedule(30000); return; }
      const active = await runtime.refreshLive();
      const watching = view === 'downloads' || view.startsWith('torrent:');
      if (alive) schedule(active || watching && !gameRunning() ? 2500 : gameRunning() ? IN_GAME_MS : 15000);
    };
    // A short transfer can fit inside the idle interval: a changed push wakes this lane (≤1/s, never concurrent).
    const unsubscribe = subscribeTransferChanges(() => { if (alive && !running && isVisible() && Date.now() - lastRun >= 1000) { clearTimeout(timer); void loop(); } });
    const offGame = onGameActivity((playing) => { if (!playing && alive && !running) schedule(1000); }); schedule(2500);
    return () => { alive = false; clearTimeout(timer); unsubscribe(); offGame(); };
  }, [view]);

  useEffect(() => {
    if (!wizardPrompted.current && settings && settings.controller_wizard_completed === false) {
      wizardPrompted.current = true; replaceView('onboarding'); void Promise.resolve(passiveRpc('update_settings', [{ controller_wizard_completed: true }], 8000)).catch(() => undefined);  // Shown once by itself, never again (it came back at each load and update); « Relancer l’assistant initial » stays in Settings
    }
  }, [settings?.controller_wizard_completed]);

  useEffect(() => {
    let alive=true;const lane=createCoalescedPoller(async()=>{
      if(!isVisible())return 15000;
      const r=await passiveRpc('get_controller_state',[],4000).catch(()=>null);if(alive&&r)setControllerState(r);
      return gameRunning()?IN_GAME_MS:5000;
    },1000);
    const offGame=onGameActivity(()=>lane.wake()); lane.start(); return()=>{alive=false;lane.stop();offGame();};
  }, []);

  useEffect(() => {
    let alive=true;
    void (async()=>{
      try{
        if(view==='dependencies'||view==='onboarding'){await runtime.loadDependencies(true);if(!alive)return;}
        // The operation centre is read by its own loop below, at once on entry: a second read here doubled it.
      }catch(e:any){if(alive)setMsg(tr('Le Catalogue ne répond pas : ','The Catalog is not answering: ')+String(e));}
    })();
    return()=>{alive=false;};
  },[view]);

  useEffect(()=>{
    if(view!=='operations')return; let alive=true,t:any;
    const tick=async()=>{
      if(!isVisible()){if(alive)t=setTimeout(tick,5000);return;}
      try{const r=await passiveRpc('get_operation_center',[],5000);if(alive)setOperations(r||{items:[]});}catch{}
      if(alive)t=setTimeout(tick,900);
    };
    void tick(); return()=>{alive=false;clearTimeout(t);};
  },[view]);

  useEffect(() => {
    if (view !== 'qbit' && view !== 'downloads') return;
    let alive = true, t: any;
    const tick = async () => {
      if(!isVisible()){if(alive)t=setTimeout(tick,15000);return;}
      try {
        const r = await passiveRpc('qbit_manager_status', [], 10000);
        if (!alive) return;
        setQm(r); setQmError(r?.ok===false ? String(r?.error||tr('État du téléchargeur indisponible','Downloader status unavailable')) : '');
        const busy = ['starting', 'download', 'configure', 'start'].includes(r?.job?.phase);
        t = setTimeout(tick, busy ? 700 : 5000);
      } catch (e:any) {
        if (alive) { setQmError(String(e?.message||e||tr('Le téléchargeur ne répond pas','The downloader does not answer'))); t = setTimeout(tick, 5000); }
      }
    };
    void tick(); return () => { alive = false; clearTimeout(t); };
  }, [view]);

  useEffect(() => {
    if(view!=='dependencies')return;
    let alive=true,t:any,wake:any;
    const loop=async()=>{
      await new Promise((r)=>{wake=r;t=setTimeout(r,isVisible()?1800:15000);});wake=null;if(!alive)return;
      if(!isVisible()){if(alive)void loop();return;}
      try{
        const r=await passiveRpc('get_dependency_jobs',[],5000), jobs=r?.jobs||{};
        let terminalRefresh=false;
        for(const [id,job] of Object.entries<any>(jobs)){
          const phase=String(job?.phase||'idle'), key=`${id}:${phase}`;
          if(['starting','installing','download','verify','configure','start'].includes(phase)){
            for(const seen of Array.from(dependencyTerminalSeen.current) as string[]){if(seen.startsWith(`${id}:`))dependencyTerminalSeen.current.delete(seen);}
          }else if(['done','error'].includes(phase)&&!dependencyTerminalSeen.current.has(key)){
            dependencyTerminalSeen.current.add(key); terminalRefresh=true;
          }
        }
        if(alive)setDeps((prev:any)=>({...prev,items:(prev.items||[]).map((x:any)=>({...x,job:jobs[x.id]||x.job||{}}))}));
        if(terminalRefresh&&alive)await runtimeRef.current.loadDependencies(false);
      }catch{/* keep last known dependency table */}
      if(alive)void loop();
    };
    void loop(); return()=>{alive=false;clearTimeout(t);if(wake)wake();};
  },[view]);
}
