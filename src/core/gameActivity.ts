import { registerTelemetrySource } from './frontendTelemetry';

/**
 * One place that knows whether a game is running.
 *
 * Background work started by GameDeck (Steam artwork/name repair, DOM scans of Steam's
 * library and Downloads pages, game-page refreshes) is paused while any app runs, so the
 * plugin has no measurable cost in game. Sources, best first:
 *  - Steam app lifetime notifications (exact start/stop, every app launched by Steam);
 *  - SteamUIStore.RunningApps / MainRunningApp (seed when the plugin loads mid-game).
 * `steamRunningAppIds()` returns null when Steam's own list is not readable, so callers
 * never treat "unknown" as "no game".
 */
type Listener = (running: boolean) => void;
type AppListener = (appId: number, running: boolean) => void;
const appListeners = new Set<AppListener>();
const lifetime = new Map<number, number>();  // app id -> start time (ms)
const listeners = new Set<Listener>();
const deferred = new Map<string, () => void>();
let started = false, sub: any = null, lastState = false, changes = 0;

function store(): any { try { return (globalThis as any).SteamUIStore || null; } catch { return null; } }

/** App ids Steam itself reports as running, or null when that list is unavailable. */
export function steamRunningAppIds(): number[] | null {
  const s = store();
  if (!s) return null;
  try {
    const list = s.RunningApps;
    // MobX arrays may not pass Array.isArray: accept any array-like list.
    if (list && typeof list.length === 'number') return Array.from(list as ArrayLike<any>).map((a: any) => Number(a?.appid || 0)).filter((n: number) => n > 0);
    const id = Number(s.MainRunningApp?.appid || 0);
    return id > 0 ? [id] : null;
  } catch { return null; }
}

export function gameRunning(): boolean {
  const ids = steamRunningAppIds();
  if (ids === null) return lifetime.size > 0;
  const now = Date.now(), runningIds=new Set(ids);
  // Steam's authoritative list also lets us prune missed stop notifications: keep only
  // very recent starts while RunningApps catches up, so long sessions cannot accumulate
  // one stale entry per game ever launched.
  for(const [id,at] of Array.from(lifetime.entries()))if(!runningIds.has(id)&&now-at>=60000)lifetime.delete(id);
  if (ids.length) return true;
  for (const at of Array.from(lifetime.values())) if (now - at < 15000) return true;
  return false;
}

/**
 * True while a game runs and the given Steam document is not in front of the player.
 * UI helpers (tile badges, store/search panels, Downloads bridge, game-page portals) use
 * this: they stay idle under the game but work normally when the Steam overlay is opened.
 */
export function steamUiIdle(doc?: Document | null): boolean {
  if (!gameRunning()) return false;
  try { return !(doc || (globalThis as any).document)?.hasFocus?.(); } catch { return true; }
}

/** Re-reads Steam's state (cheap) and notifies listeners when it flipped. */
export function refreshGameActivity() { emit(); }

function emit() {
  const now = gameRunning();
  if (now === lastState) return;
  lastState = now; changes++;
  for (const cb of Array.from(listeners)) { try { cb(now); } catch {} }
  if (!now && deferred.size) {
    const due = Array.from(deferred.values()); deferred.clear();
    // Let the Steam UI settle after the game closes before background work resumes.
    setTimeout(() => { for (const cb of due) { try { cb(); } catch {} } }, 5000);
  }
}

/** When a game runs, park `cb` (one slot per key) until it ends and return true. */
export function afterGame(key: string, cb: () => void): boolean {
  if (!gameRunning()) return false;
  deferred.set(key, cb);
  return true;
}

/** For a loop a game holds — resolves when the game is over (5 s after, as `afterGame`), not on a clock; after
 * `ms` when no game runs (the loop is held by something else). One slot per key. */
export function gameOver(key: string, ms: number): Promise<void> {
  return new Promise((resolve) => { if (!afterGame(key, () => resolve())) setTimeout(resolve, ms); });
}

/** Called with the new state each time "a game is running" flips. Returns an unsubscribe. */
export function onGameActivity(cb: Listener): () => void {
  listeners.add(cb);
  return () => { listeners.delete(cb); };
}

/**
 * `attach` (an observer of Steam's whole document, a loop that re-arms itself) stays connected only while no game
 * runs. Under a game it is detached — Steam's interface is not paused there, so the clock, the friends and the downloads
 * kept feeding it records — and `resumed` runs once when the game ends: one pass instead of everything missed.
 * Returns the stop, which also detaches.
 */
// Something playing in MediaDeck counts as a game for the watchers of
// the page — they woke at each line of a live chat. Read through MediaDeck's public interface and its event only.
const MEDIA_EVENT = 'mediadeck-now-playing';
function mediaPlaying(): boolean { try { return !!(globalThis as any).MediaDeckNowPlaying?.get?.(); } catch { return false; } }
export function outsideGames(attach: () => () => void, resumed?: () => void): () => void {
  const busy = () => gameRunning() || mediaPlaying();
  let detach: (() => void) | null = busy() ? null : attach();
  const sync = () => {
    if (busy()) { detach?.(); detach = null; return; }
    if (!detach) { detach = attach(); try { resumed?.(); } catch {} }
  };
  const off = onGameActivity(() => sync());
  try { globalThis.addEventListener?.(MEDIA_EVENT, sync); } catch {}
  return () => { off(); try { globalThis.removeEventListener?.(MEDIA_EVENT, sync); } catch {} detach?.(); detach = null; };
}

/** Test/diagnostic hook: same path as a Steam lifetime notification. */
export function noteAppLifetime(appId: number, running: boolean) {
  const id = Number(appId);
  if (!Number.isFinite(id) || id <= 0) return;
  if (running) lifetime.set(id, Date.now()); else lifetime.delete(id);
  emit();
  for (const cb of Array.from(appListeners)) { try { cb(id >>> 0, running); } catch {} }
}

/**
 * Steam's own word that an app — any app, Steam's included — started or stopped, for whoever needs the app itself.
 * One subscription for the whole plugin (five of them, each a call from Steam at every
 * start and stop). Returns an unsubscribe.
 */
export function onAppLifetime(cb: AppListener): () => void {
  appListeners.add(cb);
  return () => { appListeners.delete(cb); };
}

export function startGameActivity(steamClient: any = (globalThis as any).SteamClient): { remove: () => void } {
  if (started) return { remove: () => {} };
  started = true;
  lastState = gameRunning();
  try {
    sub = steamClient?.GameSessions?.RegisterForAppLifetimeNotifications?.((n: any) => noteAppLifetime(Number(n?.unAppID), Boolean(n?.bRunning))) || null;
  } catch { sub = null; }
  return { remove: () => {
    started = false; lifetime.clear(); listeners.clear(); appListeners.clear(); deferred.clear(); lastState = false;
    try { sub?.unregister?.(); sub?.Unregister?.(); } catch {}
    sub = null;
  } };
}

registerTelemetrySource('game_activity', () => ({ running: gameRunning(), lifetime: Array.from(lifetime.keys()).slice(0, 8), steam: steamRunningAppIds(), changes, deferred: Array.from(deferred.keys()) }));
