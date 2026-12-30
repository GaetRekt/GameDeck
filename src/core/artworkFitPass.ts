import { rpcWithTimeout } from './rpc';
import { currentSteamAccountId } from './steamArtworkPolicy';
import { uiRecentlyActive } from './uiActivity';
import { registerWorker } from './backgroundWorkers';
import { gameOver } from './gameActivity';
import { applyArtwork } from '../steamCatalogArtwork';
import { dressCommunityShortcut } from './communityArtwork';

/** The repair pass of the pictures of GameDeck's own Steam shortcuts (covers stretched as heroes, blurred store
 * backgrounds as heroes, logos missing, no icon on any shortcut were seen on a console). Each Catalog shortcut
 * and each launcher association is asked for the pictures it is missing — the backend now counts a hero that is a
 * stretched cover, a small picture or a store's blurred background as missing, and lets Steam's own picture replace
 * a 16:9 hero or a 3:4 box —, and an icon is set where there is none. A picture the player chose stays. Run two
 * minutes after a start when nobody is browsing and no game runs: at once for a new pass, then once a week. */
export const FIT_KEY = 'gamedeck-artwork-fit-pass', FIT_VERSION = 2, WEEK = 7 * 86_400_000;
/** Version 2: one pass again after the update, for the icons the first one could not find (MW3's). A pass with a picture or an icon that failed (MW3's, silently) is run again an hour later, not a week later. */
export const RETRY = 3_600_000;
const KINDS = ['cover', 'hero', 'logo', 'header'];
const worker = registerWorker('artwork-fit', 'pause', 'gives the Catalog’s shortcuts the pictures and icon they miss');
let stopped = true, forced = false, timer: ReturnType<typeof setTimeout> | null = null;

export function fitPassDue(storage: any = (globalThis as any).localStorage, now = Date.now()): boolean {
  try { const last = JSON.parse(storage?.getItem?.(FIT_KEY) || '{}'); return last?.v !== FIT_VERSION || !(now - Number(last?.at || 0) < (Number(last?.failed) > 0 ? RETRY : WEEK)); }
  catch { return true; }
}

type Deps = {
  call?: (method: string, args: any[], ms?: number) => Promise<any>;
  apply?: (appId: number, g: any, replace: boolean, kinds: string[]) => Promise<any>;
  dress?: (appId: number, from: any) => Promise<any>;
  apps?: any; account?: number; alive?: () => boolean; storage?: any; now?: () => number;
};

/** One pass; `deferred` when the player came back or a game started (the pass is run again later). */
export async function runArtworkFitPass(deps: Deps = {}) {
  const call = deps.call || ((m: string, a: any[], ms = 40000) => rpcWithTimeout(m, a, ms));
  const apply = deps.apply || ((id: number, g: any, r: boolean, k: string[]) => applyArtwork(id, g, r, k));
  const dress = deps.dress || dressCommunityShortcut;
  const apps = deps.apps || (globalThis as any).SteamClient?.Apps, account = deps.account ?? currentSteamAccountId();
  const alive = deps.alive || (() => true), now = deps.now || Date.now;
  const out = { ok: false, shortcuts: 0, applied: 0, icons: 0, failed: 0, deferred: false };
  if (!account || !apps?.SetCustomArtworkForApp) return out;
  const targets = await call('get_artwork_fit_targets', [account]);
  if (!targets?.ok) return out;
  const catalog = Array.isArray(targets.catalog) ? targets.catalog.slice(0, 256) : [];
  const rows = catalog.length ? await call('get_catalog_steam_projection', [catalog.map((t: any) => String(t.id))], 30000) : [];
  const by = new Map((Array.isArray(rows) ? rows : []).map((g: any) => [String(g?.id), g]));
  const stop = () => { out.deferred = true; return out; };
  for (const t of catalog) {
    if (!alive()) return stop();
    const g: any = by.get(String(t.id));
    if (!g || Number(g.steam_appid) !== Number(t.app_id)) continue;
    out.shortcuts++;
    const r: any = await apply(Number(t.app_id), g, false, KINDS);
    if (r?.deferred) return stop();
    out.applied += Number(r?.applied || 0); out.failed += Number(r?.failed || 0);
  }
  for (const t of Array.isArray(targets.community) ? targets.community.slice(0, 64) : []) {
    if (!alive()) return stop();
    out.shortcuts++;
    const r: any = await dress(Number(t.app_id), t.artwork_from);
    out.applied += Number(r?.applied || 0); out.failed += Number(r?.failed || 0);
  }
  for (const t of Array.isArray(targets.icons) ? targets.icons.slice(0, 256) : []) {
    if (!alive()) return stop();
    const r: any = await call('get_shortcut_icon', [account, Number(t.app_id)]);
    if (r?.ok && typeof r.path === 'string' && r.path && typeof apps.SetShortcutIcon === 'function') {
      try { await Promise.resolve(apps.SetShortcutIcon(Number(t.app_id), r.path)); out.icons++; } catch { out.failed++; }
    } else if (!r?.ok) out.failed++;
  }
  out.ok = true;
  try { deps.storage?.setItem?.(FIT_KEY, JSON.stringify({ v: FIT_VERSION, at: now(), ...(out.failed ? { failed: out.failed } : {}) })); } catch { /* run again next start */ }
  return out;
}

async function run(): Promise<void> {
  timer = null;
  if (stopped || (!forced && !fitPassDue())) return;
  while (!stopped && (worker.held() || uiRecentlyActive(3000))) { worker.waited(); await gameOver('artwork-fit', 5000); }
  if (stopped) return;
  worker.ran(); forced = false;
  let r: any = null;
  try { r = await runArtworkFitPass({ alive: () => !stopped && !worker.held() && !uiRecentlyActive(1800), storage: (globalThis as any).localStorage }); }
  catch { r = null; }
  if (!stopped && (!r?.ok || r.deferred)) { forced = true; timer = setTimeout(() => void run(), 60_000); }
  else if (!stopped && r?.failed > 0) timer = setTimeout(() => void run(), RETRY);   // what failed is asked again in an hour
}

/** A game just installed: its pictures were maybe put off while the player was browsing (SuperTux had no hero
 * after its installation). The pass runs again a minute later, once nobody browses. */
export function requestArtworkFitPass(): void { forced = true; if (!stopped && !timer) timer = setTimeout(() => void run(), 60_000); }
export function startArtworkFitPass(): void { stopped = false; worker.start(); if (!timer) timer = setTimeout(() => void run(), 120_000); }
export function stopArtworkFitPass(): void { stopped = true; worker.stop(); if (timer) clearTimeout(timer); timer = null; }
