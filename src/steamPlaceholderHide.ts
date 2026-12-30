/** The Catalogue's Steam shortcuts of games not installed yet (« Catalogue · à installer »,
 * eleven on the console) filled Steam's « Tous les jeux » with tiles that start nothing. They go into Steam's own hidden
 * collection (« Cachés »), the way Steam itself puts a game out of sight: nothing is removed, the shortcut, its collection
 * and its page stay, and the game comes back by itself once installed.
 *
 * Only what the Catalogue hid is ever shown again; a tile the player hid stays hidden, and a tile the player showed again
 * after the Catalogue hid it is never hidden a second time (the ids the Catalogue hid are kept, per console, in
 * localStorage). Nothing runs under a game (the worker's pause). */
import { catalogCacheState, getCatalogRows } from './steamCatalogCache';
import { hiddenInSteam, installedHere } from './steamCatalogCollections';
import { registerWorker } from './core/backgroundWorkers';
import { placeholderPlan, type Plan } from './core/placeholderPlan';
export { placeholderPlan };

const KEY = 'gamedeck-hidden-placeholders';
const DEBOUNCE_MS = 5000;
export type Env = {
  rows?: () => any[]; ready?: () => boolean;
  hidden?: () => number[]; setHidden?: (ids: number[], on: boolean) => unknown;
  load?: () => number[]; save?: (ids: number[]) => void; known?: (id: number) => boolean; appsRead?: () => boolean;
};
const steam = () => (globalThis as any).collectionStore;
const defaults: Required<Env> = {
  rows: () => getCatalogRows() as any[], ready: () => catalogCacheState() === 'loaded',
  hidden: () => [...hiddenInSteam()],
  setHidden: (ids, on) => steam()?.SetAppsAsHidden?.(ids, on),
  load: () => { try { const v = JSON.parse(globalThis.localStorage?.getItem(KEY) || '[]'); return Array.isArray(v) ? v.map(Number) : []; } catch { return []; } },
  save: (ids) => { try { globalThis.localStorage?.setItem(KEY, JSON.stringify(ids)); } catch { /* a private profile: forgotten */ } },
  // A row may keep the number of a shortcut Steam no longer has (26 of 37 there): only Steam's own apps
  known: (id) => { try { return !!(globalThis as any).appStore?.GetAppOverviewByAppID?.(id); } catch { return false; } },
  // Steam's list of apps is read once it holds some (an empty store is a list not read yet, never « every shortcut gone »)
  appsRead: () => { try { const s = (globalThis as any).appStore; return Number(s?.allApps?.length ?? s?.m_mapApps?.size ?? 0) > 0; } catch { return false; } },
};

/** One pass: Steam told what to hide and show again; what the Catalogue hid, kept. */
export async function hidePlaceholders(env: Env = {}): Promise<Plan | null> {
  const e = { ...defaults, ...env };
  if (!e.ready() || typeof steam()?.SetAppsAsHidden !== 'function' && !env.setHidden) return null;
  const rows = e.rows();
  const toInstall = rows.filter((g) => !installedHere(g)).map((g) => Number(g?.steam_appid) >>> 0).filter(Boolean);
  const waiting = toInstall.filter((id) => e.known(id));
  const installed = rows.filter(installedHere).map((g) => g?.steam_appid);
  // Gone = Steam's list is read and has it no more, and no row of the Catalogue waits on it (else kept, see placeholderPlan)
  const mine = e.load(), rowIds = new Set([...toInstall, ...installed.map((n) => Number(n) >>> 0)]);
  const gone = e.appsRead() ? mine.filter((id) => !rowIds.has(Number(id) >>> 0) && !e.known(Number(id) >>> 0)) : [];
  const plan = placeholderPlan(waiting, installed, mine, e.hidden(), gone);
  if (plan.hide.length) await Promise.resolve(e.setHidden(plan.hide, true));
  if (plan.show.length) await Promise.resolve(e.setHidden(plan.show, false));
  e.save(plan.mine);
  // the collections follow what Steam shows (steamCollectionsKeeper)
  if (plan.hide.length + plan.show.length) globalThis.dispatchEvent?.(new Event('gamedeck-hidden-changed'));
  return plan;
}

export function applyPlaceholderHider(env: Env = {}) {
  let alive = true, timer: any = null, running = false, again = false;
  const worker = registerWorker('placeholder-hider', 'pause', 'puts the Catalogue’s shortcuts of games to install out of Steam’s « All games »');
  const run = async () => {
    timer = null;
    if (!alive) return;
    if (running) { again = true; return; }   // a change while Steam is being told: one more pass at its end
    if (worker.held()) { timer = setTimeout(run, 60000); return; }
    running = true; worker.ran();
    let plan: Plan | null = null, failed = '';
    try { plan = await hidePlaceholders(env); } catch (error) { failed = String((error as any)?.message || error).slice(0, 200); console.warn('[GameDeck] placeholders not hidden', error); }
    finally { running = false; }
    // what the last pass did, read by the checks and the diagnostic (no list of games)
    try { (globalThis as any).GameDeckPlaceholders = { at: Date.now(), ready: plan !== null, hidden: plan?.hide.length ?? 0, shown: plan?.show.length ?? 0, kept: plan?.mine.length ?? 0, failed }; } catch { /* read-only realm */ }
    // The catalogue is read later than this first pass — asked again until it is
    if (again) { again = false; kick(); }
    else if (plan === null && alive && !timer) timer = setTimeout(run, 30000);
  };
  const kick = () => { if (!alive) return; clearTimeout(timer); timer = setTimeout(run, DEBOUNCE_MS); };
  window.addEventListener('gamedeck-catalog-changed', kick);
  kick();
  return { remove: () => { alive = false; clearTimeout(timer); worker.stop(); window.removeEventListener('gamedeck-catalog-changed', kick); } };
}
