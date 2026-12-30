/**
 * The achievements of GameDeck's games without Steam, for GameDeck's pages and for the other plugins of Steam
 * (NovaHome's home and game sheet). Every Decky plugin runs in the same JS context of Steam: while GameDeck is loaded,
 * it puts there a small interface that stays the same from one version to the next.
 *
 *   globalThis.GameDeckAchievements = {
 *     version: 1,
 *     get(appid: number): AchievementRecord | null,          // what GameDeck already holds, at once; null: not held yet
 *     list: AchievementSummary[],                          // every game known, without its items
 *     load(appid: number): Promise<AchievementRecord | null>, // asks GameDeck (then `get` has it); during a game: what is kept
 *     subscribe(cb: (appid: number) => void):  => void,    // called on each change; returns the unsubscribe
 *   }
 *   AchievementRecord = { version: 1, appid, steam_appid, catalog_id, title, source, language, definitions, total,
 *     unlocked, all_unlocked, updated, items: [{ id, name, description, hidden, unlocked, time, icon, icon_locked,
 *     percent, progress }] }   — the shared file of the backend (gamedeck/core/achievement_record.py)
 *   AchievementSummary = the same without `items` (and `language`).
 *
 * `appid` is the Steam shortcut's AppID as Steam's interface writes it (unsigned); the game's own Steam AppID
 * (`steam_appid`) is accepted too. `source`: 'gse' | 'goldberg' | 'empress' | 'codex' | 'rune' | 'onlinefix'.
 * On each change GameDeck sends `window.dispatchEvent(new CustomEvent('gamedeck-achievements', { detail: { appid } }))`
 * (appid 0: the list itself changed), once when the interface is put in place, and a last time (appid 0) when the plugin
 * is unloaded, after removing `globalThis.GameDeckAchievements`. A reader calls `get` again on the event rather than
 * trust `detail`, and treats a missing interface (GameDeck absent or older than) as nothing known.
 *
 * Guarantees: fields may be added, none will go or change meaning (`version` says it); what `get` and `list` return
 * are copies, plain JSON; nothing here runs during a game — `load` answers from what is kept then, and the list is
 * first asked once the game is over; GameDeck never writes an unlock anywhere (Steam, RetroAchievements, the game).
 */
import { rpcWithTimeout } from './rpc';
import { afterGame } from './gameActivity';

export const GLOBAL = 'GameDeckAchievements';
export const EVENT = 'gamedeck-achievements';
export type AchievementItem = { id: string; name: string; description: string; hidden: boolean; unlocked: boolean; time: number;
  icon: string; icon_locked: string; percent: number | null; progress: { current: number; max: number } | null };
export type AchievementSummary = { appid: number; steam_appid: number; catalog_id: string; title: string; source: string;
  definitions: string; total: number; unlocked: number; all_unlocked: boolean; updated: number };
export type AchievementRecord = AchievementSummary & { version: 1; language: string; items: AchievementItem[] };
type Call = (name: string, args?: any[], ms?: number) => Promise<any>;

const records = new Map<number, AchievementRecord>(), summaries = new Map<number, AchievementSummary>();
const listeners = new Set<(appid: number) => void>();
let call: Call = rpcWithTimeout, scope: any = globalThis;
const copy = <T,>(x: T): T => JSON.parse(JSON.stringify(x));
const key = (appid: any) => (Number(appid) >>> 0);

function find(appid: number): number {
  const id = key(appid);
  if (records.has(id) || summaries.has(id)) return id;
  for (const s of summaries.values()) if (s.steam_appid === id) return s.appid;
  for (const r of records.values()) if (r.steam_appid === id) return r.appid;
  return 0;
}
function changed(appid: number) {
  for (const cb of Array.from(listeners)) { try { cb(appid); } catch { /* a reader's error stays its own */ } }
  try { scope.dispatchEvent?.(new CustomEvent(EVENT, { detail: { appid } })); } catch { /* nobody listens */ }
}

/** A record the backend gave (end of a session, a game page): kept, then said. */
export function remember(record: any): AchievementRecord | null {
  if (!record || record.version !== 1 || !Array.isArray(record.items) || !(key(record.appid) > 0)) return null;
  const r = copy(record) as AchievementRecord, { items: _items, language: _language, version: _version, ...summary } = r;
  records.set(r.appid, r); summaries.set(r.appid, summary as AchievementSummary); changed(r.appid);
  return r;
}
export function getAchievements(appid: number): AchievementRecord | null {
  const id = find(appid), r = id ? records.get(id) : undefined;
  return r ? copy(r) : null;
}
export async function loadAchievements(appid: number): Promise<AchievementRecord | null> {
  const id = key(appid);
  if (!(id > 0)) return null;
  try { const r = await call('get_game_achievements', [find(id) || id], 20000); return r?.ok ? remember(r.record) || getAchievements(id) : getAchievements(id); }
  catch { return getAchievements(id); }
}
async function loadIndex() {
  try {
    const r = await call('get_achievements_index', [], 15000);
    for (const s of Array.isArray(r?.items) ? r.items : []) if (key(s?.appid) > 0) summaries.set(key(s.appid), copy(s));
    changed(0);
  } catch { /* the backend starts later: the next session end fills it */ }
}

/** Puts the interface in place (plugin load) and returns what takes it away (unload). `deps` for the benches. */
export function startGameDeckAchievements(deps: { call?: Call; scope?: any; later?: (key: string, cb: () => void) => boolean } = {}) {
  call = deps.call || rpcWithTimeout; scope = deps.scope || globalThis;
  const face = Object.freeze({
    version: 1,
    // GameDeck says an unlock with ITS one sound (the pack's « succès »): a reader adds none of its own
    sounds: true,
    get: (appid: number) => getAchievements(appid),
    list: () => Array.from(summaries.values()).map(copy),
    load: (appid: number) => loadAchievements(appid),
    subscribe: (cb: (appid: number) => void) => { if (typeof cb !== 'function') return () => {}; listeners.add(cb); return () => { listeners.delete(cb); }; },
  });
  scope[GLOBAL] = face; changed(0);
  const later = deps.later || afterGame;
  if (!later('gamedeck-achievements-index', () => { void loadIndex(); })) void loadIndex();   // never asked during a game
  return { remove: () => {
    if (scope[GLOBAL] === face) delete scope[GLOBAL];
    listeners.clear(); records.clear(); summaries.clear();
    try { scope.dispatchEvent?.(new CustomEvent(EVENT, { detail: { appid: 0 } })); } catch { /* nobody listens */ }
  } };
}
