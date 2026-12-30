/** What was put in Steam for each shortcut (`<app id>:<kind>` → the picture's key), kept in the page's local storage — which
 * Steam and every plugin share, some five million characters for all of them. Only shortcuts Steam still has are kept: those of
 * removed ones (28 800 signatures of 13 600 shortcuts, 34 of them alive) took half of what everybody used. No import. */

const KEY = 'gamedeck-steam-artwork-assets-v1';
const SHORTCUT_TYPE = 1073741824;
const PRUNE_AFTER_MS = 180000, PRUNE_AGAIN_MS = 60000;
let held: Record<string, string> | null = null, count = 0, changed = false;
let writeTimer: any = null, pruneTimer: any = null;

export function artSigs(): Record<string, string> {
  if (held) return held;
  try { const j = JSON.parse(localStorage.getItem(KEY) || '{}'); held = j && typeof j === 'object' && !Array.isArray(j) ? j : {}; } catch { held = {}; }
  count = Object.keys(held as object).length;
  return held as Record<string, string>;
}
// 4 assets x ~8k games: written at most every 20 s while assets are applied, and once more when the plugin stops
function persist() { writeTimer = null; if (!changed || !held) return; changed = false; try { localStorage.setItem(KEY, JSON.stringify(held)); } catch { /* full or private: asked again */ } }
function touched() { changed = true; if (!writeTimer) writeTimer = setTimeout(persist, 20000); }
export function rememberArtSig(appId: number, kind: string, sig: string) {
  if (!sig) return;
  const m = artSigs(), key = `${appId}:${kind}`;
  if (m[key] === sig) return;
  if (!Object.prototype.hasOwnProperty.call(m, key)) count++;
  m[key] = sig;
  if (count > 40000) { const keys = Object.keys(m); for (const k of keys.slice(0, keys.length - 32000)) delete m[k]; count = Object.keys(m).length; }
  touched();
}
export function forgetArtSig(appId: number, kind: string) { const m = artSigs(), key = `${appId}:${kind}`; if (key in m) { delete m[key]; count--; touched(); } }

/** The shortcuts Steam's library has now; null while its list is empty or holds no shortcut yet (never « all removed »). */
export function steamShortcutIds(store: any = (globalThis as any).appStore): Set<number> | null {
  const ids = new Set<number>();
  try { store?.m_mapApps?.forEach?.((o: any, k: any) => { if (Number(o?.app_type) === SHORTCUT_TYPE) ids.add(Number(o?.appid ?? k) >>> 0); }); } catch { return null; }
  return ids.size ? ids : null;
}
/** The signatures of shortcuts Steam no longer has are given back; how many went. */
export function pruneArtSigs(known: Set<number> | null): number {
  if (!known || !known.size) return 0;
  const m = artSigs();
  let gone = 0;
  for (const key of Object.keys(m)) {
    const id = Number(key.slice(0, key.indexOf(':'))) >>> 0;
    if (id >= 0x80000000 && !known.has(id)) { delete m[key]; gone++; }
  }
  if (gone) { count -= gone; touched(); }
  return gone;
}
/** Once per start, when nobody plays nor browses and Steam's list has stopped growing between two looks. */
export function startArtSigPrune(busy: () => boolean) {
  clearTimeout(pruneTimer);
  let before = -1;
  const look = () => {
    const known = busy() ? null : steamShortcutIds();
    if (known && known.size === before) { pruneTimer = null; pruneArtSigs(known); return; }
    before = known ? known.size : -1;
    pruneTimer = setTimeout(look, PRUNE_AGAIN_MS);
  };
  pruneTimer = setTimeout(look, PRUNE_AFTER_MS);
}
/** Written before Decky unloads the plugin, so that an old bundle cannot write stale signatures later. */
export function stopArtSigs() { clearTimeout(pruneTimer); clearTimeout(writeTimer); pruneTimer = null; persist(); held = null; count = 0; }
