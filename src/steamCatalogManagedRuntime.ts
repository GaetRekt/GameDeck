import { useEffect, useRef, useState } from 'react';
import { watchCatalogEntry } from './core/catalogEntryRefresh';
import { createCoalescedPoller } from './core/coalescedPoller';
import { type CatalogGame, refreshCatalogCache, rpc, safeRpc, shortcutInfo } from './steamCatalogState';
import { tr, said } from './core/i18n'; import { useNewProgram } from './core/movedProgram';
import { syncCatalogShortcut } from './steamCatalogSync';
import { buildCatalogManagedActions } from './steamCatalogManagedActions';
import { sourceCapabilityBadges } from './steamLike';
import { readCachedTransfer, writeCachedTransfer } from './steamCatalogTransferCache';
import { useCatalogReleasePrefetch } from './steamCatalogReleasePrefetch';
import { pollInterval, pushedFeed } from './core/transferPush'; import { heldView } from './core/transferProgressState';
import { onGameActivity, steamUiIdle } from './core/gameActivity'; import { useCatalogMediaPrefetch } from './steamCatalogMediaPrefetch';
/** Compatibility exports used by the runtime harness and diagnostics. */
export function cachedTransfer(id: string): any | null { return readCachedTransfer(id); }
export function rememberTransfer(id: string, t: any | null) { writeCachedTransfer(id, t); }
function recentTransfer(id: string): any | null { return readCachedTransfer(id, 8000); }
export function useCatalogManagedRuntime(initial: CatalogGame, appId = 0) {
  const [g, setG] = useState(initial);
  const [busy, setBusy] = useState('');
  const [progress, setProgress] = useState(() => Number(cachedTransfer(initial.id)?.progress || 0));
  const [msg, setMsg] = useState('');
  const [sourceIndex, setSourceIndex] = useState(0);
  const [transfer, setTransfer] = useState<any | null>(() => cachedTransfer(initial.id));
  const [armed, setArmed] = useState(false);
  const [rollbackArmed, setRollbackArmed] = useState(false);
  const [backups, setBackups] = useState<any[]>([]);
  const [winDeps, setWinDeps] = useState<any>(null);
  const installedRef = useRef(Boolean(initial.installed));
  useCatalogMediaPrefetch(g,appId);

  useEffect(() => {
    let alive = true;
    if (!g.installed) { setWinDeps(null); return () => { alive = false; }; }
    void safeRpc('get_catalog_windows_deps', g.id).then((r: any) => { if (alive) setWinDeps(r?.ok ? r : null); });
    return () => { alive = false; };
  }, [g.id, g.installed, g.installed_version]);

  const installWindowsDeps = async () => {
    setBusy(tr('Installation des composants requis…','Installing the required components…')); setMsg('');
    const r = await safeRpc('install_catalog_windows_deps', g.id);
    setBusy('');
    if (r?.ok) {
      setWinDeps({ ...(winDeps || {}), pending: false, done: true, failed: Array.isArray(r?.failed_items) ? r.failed_items : [] });
      setMsg(r.failed ? said.warn(tr(`${r.failed} ${r.failed>1?'composants non installés':'composant non installé'} · voir le journal`,`${r.failed} ${r.failed>1?'components':'component'} not installed · see the log`)) : said.ok(tr('Composants requis installés','Required components installed')));
    } else setMsg(said.error(r?.error || tr('Composants non installés','Components not installed')));
    return r;
  };

  useEffect(() => {
    const now=Boolean(g.installed);
    if(now&&!g.adopted_shortcut&&!g.steam_native_link)void(async()=>{try{const p=await safeRpc('get_catalog_shortcut_payload',g.id);if(!installedRef.current||p?.direct_shortcut){await syncCatalogShortcut(g,true);await refreshCatalogCache();}}catch{}})();
    installedRef.current=now;
  },[g.installed,g.steam_appid,g.installed_game_id,g.adopted_shortcut,g.steam_native_link]);

  useEffect(()=>{
    let alive=true;
    if(!g.installed){setBackups([]);return()=>{alive=false};}
    void rpc('get_catalog_update_backups')(g.id).then((r:any)=>{if(alive)setBackups(r?.items||[]);}).catch(()=>{if(alive)setBackups([]);});
    return()=>{alive=false};
  },[g.id,g.installed,g.installed_version]);

  useCatalogReleasePrefetch(g,setG);

  useEffect(()=>{
    if(!g.adopted_shortcut || !g.steam_appid)return;
    let alive=true;
    void (async()=>{try{
      const info=await shortcutInfo(Number(g.steam_appid));const r=await rpc('refresh_adopted_shortcut')(g.id,info);
      if(alive&&r?.ok&&r?.changed&&r?.catalog){setG(r.catalog);setMsg(r?.moved?said.ok(tr('Nouveau chemin du raccourci adopté','New path of the adopted shortcut taken')):said.ok(tr('Raccourci adopté actualisé','Adopted shortcut refreshed')));}
    }catch{}})();
    return()=>{alive=false};
  },[g.id,g.adopted_shortcut,g.steam_appid]);

  // Steam owns focus on native app-details pages. Never synthesize DOM focus here.
  // Reuse Downloads' unified feed and keep the local snapshot during hand-off.
  useEffect(() => {
    let alive = true, inFlight: Promise<boolean> | null = null, lastState = '', entryAt = 0;
    const mine = (d: any) => {
      if(d?.identity_mismatch || String(d?.state||'')==='identityBlocked')return false;
      return !!d?.catalog_id && String(d.catalog_id) === String(initial.id);
    };
    const tick = () => {
      if (inFlight) return inFlight;
      inFlight = (async () => {
        try {
          // Pushed feed instead of the feed RPC; entry re-read on a state change only.
          const pushed = pushedFeed(), feed = pushed || await rpc('get_steam_downloads_feed')();
          const cur = Array.isArray(feed?.items) ? feed.items.find((d: any) => mine(d)) : null, state = `${cur?.id || ''}:${cur?.status || ''}`;
          if (entryRefresh.pending() || !pushed || state !== lastState || Date.now() - entryAt > 15000) { const revision = entryRefresh.revision(), x = await rpc('get_catalog_entry')(initial.id) || (appId ? await rpc('get_catalog_by_appid')(appId) : null); /* joined with another entry: its shortcut names the game it became */ lastState = state; entryAt = Date.now(); entryRefresh.didRead(revision); if (alive && x) setG(x); }
          if (alive) {
            const shown = cur?.status === 'installing' ? Number(cur?.install_progress || 0) : Number(cur?.progress || 0);
            // A queued transfer can take a few seconds to enter the unified feed. Keep the
            // freshly-created local snapshot during that hand-off instead of flashing back
            // to the non-installed state. The feed becomes authoritative after 8 s.
            const local = cur ? null : recentTransfer(initial.id);
            const next = heldView(cur ? { ...cur, progress: shown } : local);
            setTransfer(next);
            if (cur || !local) rememberTransfer(initial.id, next);
            if (cur) setProgress(shown);
          }
          return !!cur || !!recentTransfer(initial.id);
        } catch { return false; }
      })().finally(() => { inFlight = null; });
      return inFlight;
    };
    const poller = createCoalescedPoller(async () => {
      if((typeof document!=='undefined'&&document.visibilityState==='hidden')||steamUiIdle())return steamUiIdle()?30000:8000;
      const busyTransfer=await tick();return pollInterval(busyTransfer ? 900 : 4000);
    });
    const wake = () => { if (!steamUiIdle()) poller.wake(); };
    const entryRefresh = watchCatalogEntry(initial.id, appId, wake);
    const offGame = onGameActivity((running) => { if (!running) wake(); });
    const visibility = () => { if (typeof document === 'undefined' || document.visibilityState !== 'hidden') wake(); };
    window.addEventListener('gamedeck-transfer-changed', wake);
    if (typeof document !== 'undefined') document.addEventListener('visibilitychange', visibility);
    poller.start();
    return () => {
      alive = false; poller.stop(); offGame();
      entryRefresh.remove(); window.removeEventListener('gamedeck-transfer-changed', wake);
      if (typeof document !== 'undefined') document.removeEventListener('visibilitychange', visibility);
    };
  }, [initial.id, initial.title, appId]);

  // Actions (install queued, cancel, finalise…) keep the return-to-page snapshot in sync.
  const setTransferRemembered = (t: any | null) => { setTransfer(t); rememberTransfer(initial.id, t); };
  const actions = buildCatalogManagedActions({
    g, setG, appId, sourceIndex, setSourceIndex, setBusy, setMsg,
    transfer, setTransfer: setTransferRemembered, setProgress, backups, setBackups,
    rollbackArmed, setRollbackArmed, armed, setArmed, winDeps, installWindowsDeps,
  });

  const newProgram = useNewProgram({ rpc: (name, ...args) => rpc(name)(...args), info: shortcutInfo }, { g, appId, setG, setBusy, setMsg });
  const { sources } = actions;
  const capabilityBadges = sourceCapabilityBadges(sources);
  return {
    g, busy, progress, msg, transfer, backups, winDeps, capabilityBadges, ...newProgram,
    minutes: Math.floor(Number(g.playtime_seconds || 0) / 60),
    ...actions,
  };
}
