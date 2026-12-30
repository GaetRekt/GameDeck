/** Steam's shortcuts of the Catalogue that an earlier version named without their last signs (« N++ » shown
 * « N », « Pac-Man Museum+ » « Pac-Man Museum ») take their whole name back, once the catalogue is read: a shortcut is renamed
 * only when the name Steam shows is the Catalogue's name less signs at its end, and only when it is the Catalogue's own
 * shortcut. Nothing under a game (the worker's pause); a few tens of writes at most, once. */
import { restoredName } from './core/shortcutName';
export { restoredName };
import { catalogCacheState, getCatalogRows } from './steamCatalogCache';
import { nameMayBePatched } from './steamCatalogPresentationRepair';
import { registerWorker } from './core/backgroundWorkers';

export type NameEnv = { rows?: () => any[]; ready?: () => boolean; shown?: (appId: number) => string; mine?: (g: any, appId: number) => Promise<boolean>; rename?: (appId: number, name: string) => unknown };
const defaults: Required<NameEnv> = {
  rows: () => getCatalogRows() as any[], ready: () => catalogCacheState() === 'loaded',
  shown: (appId) => { try { return String((globalThis as any).appStore?.GetAppOverviewByAppID?.(appId)?.display_name ?? ''); } catch { return ''; } },
  mine: (g, appId) => nameMayBePatched(g, appId),
  rename: (appId, name) => (globalThis as any).SteamClient?.Apps?.SetShortcutName?.(appId, name),
};

/** One pass: the shortcuts renamed, as [appId, name]; null when the catalogue is not read yet. */
export async function restoreCutNames(env: NameEnv = {}): Promise<Array<[number, string]> | null> {
  const e = { ...defaults, ...env };
  if (!e.ready()) return null;
  const done: Array<[number, string]> = [];
  for (const g of e.rows() || []) {
    const appId = Number(g?.steam_appid || 0) >>> 0;
    if (!appId || !g?.title) continue;
    const name = restoredName(e.shown(appId), g.title);
    if (!name || !(await e.mine(g, appId))) continue;
    try { await Promise.resolve(e.rename(appId, name)); done.push([appId, name]); } catch { /* the next start */ }
  }
  return done;
}

export function applyNameRestore(env: NameEnv = {}) {
  let alive = true, timer: any = null;
  const worker = registerWorker('name-restore', 'pause', 'gives Steam’s shortcuts of the Catalogue back the signs an earlier version cut from their names');
  const run = async () => {
    timer = null;
    if (!alive) return;
    if (worker.held()) { timer = setTimeout(run, 60000); return; }
    worker.ran();
    let done: Array<[number, string]> | null = null;
    try { done = await restoreCutNames(env); } catch (error) { console.warn('[GameDeck] names not restored', error); }
    if (done === null && alive) { timer = setTimeout(run, 30000); return; }   // the catalogue is not read yet
    if (done?.length) console.info('[GameDeck] shortcut names restored', done.length);
  };
  timer = setTimeout(run, 20000);
  return { remove: () => { alive = false; clearTimeout(timer); worker.stop(); } };
}
