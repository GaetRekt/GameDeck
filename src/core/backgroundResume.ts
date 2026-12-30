import { rpcWithTimeout } from './rpc';
import { sanitizeFrontendError } from './frontendError';
import { refreshGameActivity } from './gameActivity';
import { registerWorker } from './backgroundWorkers';

/**
 * suspend/resume recovery independent of the Quick Access panel.
 *
 * The backend's recover_after_resume (interrupted moves, managed qBittorrent restart,
 * downloads paused for a game) was only triggered by the panel's visibility/pageshow
 * listeners: after waking the console with GameDeck closed, nothing was recovered.
 * Signal: a wall-clock gap on a cheap 5 s timer (timers stop while suspended). Steam's own
 * SteamClient.System.RegisterForOnResumeFromSuspend is used where it exists; it does not on the
 * Steam of a console, so the timer is what works there.
 */
// Under a game the look is every 15 s (still below the 30 s gap that tells a suspend): a missed end of game is
// still caught, and a wake from suspend too.
const TICK_MS = 5000, GAME_TICK_MS = 15000, GAP_MS = 30000, MIN_INTERVAL_MS = 5000;

export function startBackgroundResume(
  rpc: (name: string, args?: any[], timeoutMs?: number) => Promise<any> = rpcWithTimeout,
  steamClient: any = (globalThis as any).SteamClient,
): { remove: () => void } {
  let last = 0, busy = false, lastTick = Date.now();
  const worker = registerWorker('resume-watch', 'run', 'notices a wake from suspend and a game start or stop Steam did not tell');
  const recover = async (reason: string) => {
    const now = Date.now();
    if (busy || now - last < MIN_INTERVAL_MS) return;
    busy = true; last = now; worker.inGame(); worker.ran();
    try {
      await rpc('recover_after_resume', [], 30000);
      try { window.dispatchEvent(new CustomEvent('gamedeck-transfer-changed', { detail: { reason } })); } catch {}
    } catch (e) { console.warn('[GameDeck] resume recovery', sanitizeFrontendError(e)); }
    finally { busy = false; }
  };
  let sub: any = null;
  try { sub = steamClient?.System?.RegisterForOnResumeFromSuspend?.(() => { void recover('steam-resume'); }) || null; } catch {}
  let timer: any = null;
  const tick = () => {
    const now = Date.now();
    if (now - lastTick > GAP_MS) void recover('timer-gap');
    lastTick = now;
    refreshGameActivity();  // Catches a game start/stop Steam did not notify
    timer = setTimeout(tick, worker.inGame() ? GAME_TICK_MS : TICK_MS);
  };
  timer = setTimeout(tick, TICK_MS);
  return { remove: () => {
    clearTimeout(timer); worker.stop();
    try { sub?.unregister?.(); sub?.Unregister?.(); } catch {}
  } };
}
