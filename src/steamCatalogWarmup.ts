import { catalogCacheState, refreshCatalogCache } from './steamCatalogCache';
import { registerWorker } from './core/backgroundWorkers';
import { afterGame } from './core/gameActivity';

/**
 * Warm the Steam-side catalogue cache in the background and keep it fresh.
 *
 * Plugin load used to await one refresh before installing any Steam integration and gave
 * up after a single "backend not ready"/timeout answer: Steam pages then ran the whole
 * session on an empty cache (store pages showing « Indisponible », tiles without state).
 * The warm-up retries with a bounded back-off until a real projection arrives, then does
 * a cheap freshness check (answered from the file identity, no parse) every minute while
 * Steam is visible, and immediately when it becomes visible again.
 */
export function startCatalogCacheWarmup(opts: { periodMs?: number; maxBackoffMs?: number } = {}) {
  let alive = true, timer: any = null, attempt = 0, running = false;
  const worker = registerWorker('catalogue-warmup', 'front', 'keeps the catalogue cache of the Steam pages fresh');
  const period = Math.max(15000, Number(opts.periodMs || 60000));
  const maxBackoff = Math.max(1000, Number(opts.maxBackoffMs || 15000));
  const schedule = (ms: number) => { clearTimeout(timer); if (alive) timer = setTimeout(run, ms); };
  // Under a running game the freshness check waits (the catalogue does not change while playing).
  const pageHidden = () => typeof document !== 'undefined' && document.visibilityState === 'hidden';
  async function run() {
    if (!alive || running) return;
    // Under a game a backend that is down or still booting is not retried every
    // 15 s either; nothing in Steam needs the catalogue until the player is back.
    // No look every minute under the game either — one when it ends.
    if (worker.held()) { if (!afterGame('catalogue-warmup', () => schedule(250))) schedule(period); return; }
    if (catalogCacheState() === 'loaded' && pageHidden()) { worker.waited(); schedule(period); return; }
    running = true; worker.ran();
    // First failure and then one in 20: a backend that stays down must not flood Steam's console.
    try { await refreshCatalogCache(); } catch (e) { if (attempt % 20 === 0) console.warn('[GameDeck] catalogue warm-up', e); }
    finally { running = false; }
    if (!alive) return;
    if (catalogCacheState() === 'loaded') { attempt = 0; schedule(period); }
    else schedule(Math.min(maxBackoff, 1000 * 2 ** Math.min(attempt++, 6)));
  }
  const onVisible = () => { if (!pageHidden() && !worker.inGame(null)) schedule(250); };
  try { document.addEventListener('visibilitychange', onVisible); } catch {}
  schedule(0);
  return { remove: () => { alive = false; worker.stop(); clearTimeout(timer); try { document.removeEventListener('visibilitychange', onVisible); } catch {} } };
}
