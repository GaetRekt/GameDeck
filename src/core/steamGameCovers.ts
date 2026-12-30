import { rpcWithTimeout } from './rpc';
import { currentSteamAccountId } from './steamArtworkPolicy';
import { uiRecentlyActive } from './uiActivity';
import { registerWorker } from './backgroundWorkers';
import { gameOver } from './gameActivity';

/** 50 Steam games of the library
 * have no library capsule at Steam, which then shows the header on black. Two minutes after a start, when nobody is
 * browsing and no game runs, each Steam game without a custom portrait is asked once a week: the backend answers with
 * the catalogue's box cover only when Steam has none and that cover is portrait. A portrait the player set stays. */
const DONE_KEY = 'gamedeck-steam-game-covers-v1', WEEK = 7 * 86_400_000;
const worker = registerWorker('steam-game-covers', 'pause', 'gives Steam games without any Steam cover the catalogue’s box cover');
let stopped = true, timer: ReturnType<typeof setTimeout> | null = null;

export function steamGamesWithoutCover(now = Date.now(), done: Record<string, number> = {}, w: any = globalThis): number[] {
  try {
    const apps = w.collectionStore?.allAppsCollection?.allApps || [];
    return apps.filter((a: any) => a?.app_type === 1 && a.appid > 0 && a.appid < 0x80000000
      && !(w.appStore?.GetCustomVerticalCapsuleURLs?.(a) || []).length && !(done[a.appid] && now - done[a.appid] < WEEK))
      .map((a: any) => Number(a.appid));
  } catch { return []; }
}

async function run(): Promise<void> {
  timer = null;
  const apps = (window as any).SteamClient?.Apps, account = currentSteamAccountId();
  if (stopped || !apps?.SetCustomArtworkForApp || !account) return;
  let done: Record<string, number> = {};
  try { done = JSON.parse(localStorage.getItem(DONE_KEY) || '{}') || {}; } catch { done = {}; }
  for (const id of steamGamesWithoutCover(Date.now(), done)) {
    // Held by a game it waits for its end, not 5 s at a time; held by the player's browsing, 5 s.
    while (!stopped && (worker.held() || uiRecentlyActive(3000))) { worker.waited(); await gameOver('steam-game-covers', 5000); }
    if (stopped) return;
    worker.ran();
    let reply: any = null;
    try { reply = await rpcWithTimeout('steam_game_cover', [id, account], 40000); } catch { continue; }
    if (reply?.deferred) return;
    done[id] = Date.now();
    if (reply?.ok && reply.base64 && ['jpg', 'png'].includes(reply.image_type)) {
      try { await Promise.resolve(apps.SetCustomArtworkForApp(id, reply.base64, reply.image_type, 0)); } catch { delete done[id]; }
    }
    try { localStorage.setItem(DONE_KEY, JSON.stringify(done)); } catch { /* next start asks again */ }
  }
}

export function startSteamGameCovers(): void { stopped = false; worker.start(); if (!timer) timer = setTimeout(() => void run(), 120_000); }
export function stopSteamGameCovers(): void { stopped = true; worker.stop(); if (timer) clearTimeout(timer); timer = null; }
