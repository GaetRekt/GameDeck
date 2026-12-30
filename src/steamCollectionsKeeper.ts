import { catalogCacheState, getCatalogRows } from './steamCatalogCache';
import { collectionName, collectionSpecs, syncCollections } from './steamCatalogCollections';
import { registerWorker } from './core/backgroundWorkers';
import { safeRpc } from './steamCatalogRpc';
import { currentSteamAccountId } from './core/steamArtworkPolicy';

/**
 * « Collections Steam » did nothing on a console. The collections were only
 * written at the end of a catalogue synchronisation in catalogue mode (and by a button): with that mode off, the eight
 * [GameDeck] collections stayed empty while nineteen games were installed. They now follow the catalogue whatever the
 * mode — at start, and each time the catalogue changes (an install, an uninstall, a synchronisation) — when what they
 * would hold changed; never under a game. A failure (« 0 jeu retrouvé dans Steam sur 19 ») is written in GameDeck's log.
 */
const DEBOUNCE_MS = 4000;

/** What the collections would hold and their names in Steam's language: a change of either, and only that, writes them
 * again (a collection is renamed where it is when the language changes). */
export function collectionsSignature(rows: any[], standalone: readonly number[] = []): string {
  return collectionSpecs(rows, standalone).map(([key, games]) => `${collectionName(key)}:${games.length}:${games.map((g: any) => Number(g.steam_appid || 0)).filter(Boolean).sort().join(',')}`).join('|');
}

/** The standalone clients' shortcuts of the signed-in account (backend `get_community_launcher_shortcuts`),
 * for « [GameDeck] Installés »; none when it cannot be read. */
export async function standaloneShortcutIds(call: (method: string, args: any[]) => Promise<any> = (m, a) => safeRpc(m, ...a)): Promise<number[]> {
  const account = currentSteamAccountId();
  if (!account) return [];
  try {
    const reply = await call('get_community_launcher_shortcuts', [account]);
    return Array.isArray(reply?.standalone) ? reply.standalone.map((c: any) => Number(c?.app_id)).filter((n: number) => Number.isInteger(n) && n >= 0x80000000 && n <= 0xffffffff) : [];
  } catch { return []; }
}

export function applyCollectionsKeeper(env: { sync?: typeof syncCollections; report?: (r: any) => void; standalone?: () => Promise<number[]> } = {}) {
  let alive = true, timer: any = null, last = '', running = false, again = false;
  const worker = registerWorker('steam-collections', 'pause', 'keeps the collections of the Catalogue in step with it');
  const sync = env.sync || syncCollections;
  const report = env.report || ((r: any) => { void safeRpc('report_steam_collections', r); });
  const run = async () => {
    timer = null;
    if (!alive) return;
    if (running) { again = true; return; }   // a change while the last one is being written: one more pass at its end
    if (worker.held()) { timer = setTimeout(run, 60000); return; }
    if (catalogCacheState() !== 'loaded') return;
    running = true;
    try {
      const extra = await (env.standalone || standaloneShortcutIds)().catch(() => [] as number[]);
      if (!alive) return;
      const rows = getCatalogRows(), sig = collectionsSignature(rows, extra);
      if (sig === last) { worker.waited(); return; }
      worker.ran();
      const r: any = await sync(rows, extra);
      if (r?.ok) last = sig;
      report({ ok: !!r?.ok, error: String(r?.error || ''), changed: Number(r?.changed || 0), failed: Number(r?.failed || 0) });
    } catch (e: any) { report({ ok: false, error: String(e?.message || e).slice(0, 200), changed: 0, failed: 1 }); }
    finally { running = false; if (again) { again = false; kick(); } }
  };
  const kick = () => { if (!alive) return; clearTimeout(timer); timer = setTimeout(run, DEBOUNCE_MS); };
  // … and when the Catalogue hides its games to install, or shows one again once installed (steamPlaceholderHide)
  window.addEventListener('gamedeck-catalog-changed', kick); window.addEventListener('gamedeck-hidden-changed', kick);
  kick();
  return { remove: () => { alive = false; clearTimeout(timer); worker.stop(); window.removeEventListener('gamedeck-catalog-changed', kick); window.removeEventListener('gamedeck-hidden-changed', kick); } };
}
