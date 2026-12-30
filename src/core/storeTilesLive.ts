/** What the Catalogue's screens read a quiet moment after drawing their tiles, so that a tile says what its sheet says:
 * - the tiles whose game the console has through a shortcut of Steam's library (catalogHere's rule): « Installé »;
 * - Steam's store asked for the rows' numbers (storeSourceFacts.askSteamLive): the tiles, the carousel and the sheet then read
 *   the same Steam game, name and genres; the screen draws again once it told something new. */
import { useEffect, useRef, useState } from 'react';
import { askSteamLive, rowsToAsk, steamNameOf, STEAM_LIVE_EVENT } from './storeSourceFacts';
import { tileSteamNumber } from './storeSourceFacts';
import { askNamedCovers } from './namedCovers';
import { gameShot } from './storeGameModel';
import type { HereReaders } from './catalogHere';

type Shortcut = { appid: number; name: string; exe?: string };
const NONE = new Set<string>();
/** The tiles of a page whose game the console has through a shortcut of Steam's library (the rule of the sheet and of
 * nova.stores: shortcutsHere), read a quiet moment after the page is drawn: their pill says « Installé » as their sheet does. */
export function useShortcutsHere(rows: any[], readers?: HereReaders): Set<string> {
  const list = (Array.isArray(rows) ? rows : []).filter((r) => r && typeof r.id === 'string' && !r.installed);
  const key = list.map((r) => `${r.id}:${r.title || ''}`).join('|');
  const names = list.map((r) => steamNameOf(r)).join('|');   // read again once Steam named them, what was found kept meanwhile
  const [found, setFound] = useState<{ key: string; ids: Set<string> }>({ key: '', ids: NONE });
  useEffect(() => {
    if (!readers || !list.length) return;
    let alive = true;
    const t = setTimeout(() => {
      let all: Shortcut[] = [];
      try { all = readers.shortcuts(); } catch { all = []; }
      if (!all.length) return;
      void readers.match(list, all, readers.exeOf).then((m) => { if (alive && m.size) setFound({ key, ids: new Set(m.keys()) }); }).catch(() => undefined);
    }, 500);
    return () => { alive = false; clearTimeout(t); };
  }, [key, names]);
  return found.key === key ? found.ids : NONE;
}

/** The screens' asking of Steam's store for the numbers of the rows they show (storeSourceFacts.askSteamLive), and their drawing
 * again once it told something new: the tiles, the carousel and the sheet then read the same Steam game, name and genres. */
type Call = (name: string, args: any[], ms: number) => Promise<any>;
/** Steam answers some 200 questions in five minutes to the whole console: the tiles take 120 of them at most, the rest is
 * for the sheets the player opens. */
export const TILES_ASKED = 120, TILES_WINDOW_MS = 300000;
const asked: number[] = [];
/** How many tiles may be asked for now, out of `wanted`; those are then counted. */
export function takeTileQuota(wanted: number, now = Date.now()): number {
  while (asked.length && now - asked[0] >= TILES_WINDOW_MS) asked.shift();
  const given = Math.max(0, Math.min(wanted, TILES_ASKED - asked.length));
  for (let i = 0; i < given; i++) asked.push(now);
  return given;
}
/** The rows waiting to be asked for together: those whose tile came on screen or close to it, once the player stopped going
 * through them for `quiet` ms. `ask` gives back the rows over the quota: they wait a minute. */
export function nearQueue(ask: (rows: any[]) => any[], quiet: () => number) {
  const wanted = new Map<string, any>();
  let timer: ReturnType<typeof setTimeout> | null = null;
  const run = () => {
    timer = null;
    const rows = [...wanted.values()];
    wanted.clear();
    for (const row of rows.length ? ask(rows) : []) wanted.set(String(row.id), row);
    if (wanted.size) timer = setTimeout(run, 60000);
  };
  return {
    want(row: any) { if (!row?.id) return; wanted.set(String(row.id), row); if (timer) clearTimeout(timer); timer = setTimeout(run, quiet()); },
    /** The page was turned, or left: what it had not asked is not asked. */
    clear() { wanted.clear(); if (timer) clearTimeout(timer); timer = null; },
  };
}
/** Asks for the rows whose tile is near the screen (`near`, given to the tiles) and at once for the open sheet's game
 * (`open`); `told` changes when Steam's store told more. `page`: another page forgets what the last one had not asked.
 * Closing a sheet asks nothing (the return to the grid stays short). */
export function useSteamLive(page: string, call: Call | undefined, language: string, open: any[] = [], quiet = 400): { told: number; near: (row: any) => void } {
  const [told, setTold] = useState(0), alive = useRef(true);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);
  useEffect(() => {
    const on = () => setTold((n) => n + 1);
    try { globalThis.addEventListener?.(STEAM_LIVE_EVENT, on); } catch { /* no window: a bench */ }
    return () => { try { globalThis.removeEventListener?.(STEAM_LIVE_EVENT, on); } catch { /* gone */ } };
  }, []);
  const lang = String(language || '').startsWith('fr') ? 'french' : 'english';
  const shown = (Array.isArray(open) ? open : []).filter(Boolean);
  const openKey = shown.map((x) => `${x?.id || ''}:${x?.store_appid || ''}`).join('|');
  const now = useRef({ call, lang, quiet }); now.current = { call, lang, quiet };
  const queue = useRef<ReturnType<typeof nearQueue> | null>(null);
  if (!queue.current) queue.current = nearQueue((rows) => {
    const { call: ask, lang: words } = now.current;
    if (typeof ask !== 'function') return [];
    void askNamedCovers(ask, rows.filter((r) => !tileSteamNumber(r) && !gameShot(r.artwork?.cover)).map((r) => r.title)).then((said) => { if (said && alive.current) setTold((n) => n + 1); });
    const fresh = rowsToAsk(rows, rows.length), taken = takeTileQuota(fresh.length);
    if (taken) void askSteamLive(ask, fresh.slice(0, taken), words, '', 20000);
    return fresh.slice(taken);
  }, () => now.current.quiet);
  const wanting = queue.current;
  // its end runs before the new page's tiles say they are there
  useEffect(() => () => wanting.clear(), [page]);
  useEffect(() => {
    if (!shown.length || typeof call !== 'function') return;
    void askSteamLive(call, shown, lang, '', 20000);
  }, [openKey, lang]);
  return { told, near: wanting.want };
}
