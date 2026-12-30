/** The Selection's home as it was last answered, kept in memory for the session: coming back to the rubric (LB / RB, the
 * rail, the Catalogue's entry) shows it at once instead of an empty page and six questions to the service. For ten minutes
 * nothing is asked; after that, or once the catalogue changed (a game installed, a synchronisation), it is shown and asked
 * again behind it, and the page is only drawn again if the answer differs. */
import { onModuleReset } from './moduleReset';

export const HOME_FRESH_MS = 10 * 60000;
export type KeptHome = { home: any[]; collections: any[]; genres: string[]; genreCounts: Record<string, number>; sources: string[]; platforms: string[]; storeContract: boolean; catalogFreeInstall: boolean };
const EMPTY: KeptHome = { home: [], collections: [], genres: [], genreCounts: {}, sources: [], platforms: [], storeContract: false, catalogFreeInstall: false };
let held: { key: string; at: number; value: KeptHome } | null = null;
let listening = false;
/** Changes of the catalogue that no card of the home shows. */
const UNSEEN = new Set(['platforms', 'steam-appid-fast-path', 'auto-metadata', 'metadata']);
const changed = (event: Event) => { if (held && !UNSEEN.has(String((event as CustomEvent)?.detail?.reason || ''))) held.at = 0; };
function listen() {
  if (listening || typeof window === 'undefined') return;
  listening = true;
  try { window.addEventListener('gamedeck-catalog-changed', changed); } catch { /* no window */ }
  onModuleReset(() => { try { window.removeEventListener('gamedeck-catalog-changed', changed); } catch { /* gone */ } held = null; listening = false; });
}
/** `key`: what the answer depends on (adult content shown or not). */
export function keptHome(key: string): KeptHome | null { return held?.key === key && held.value.home.length ? held.value : null; }
export function keptHomeFresh(key: string, now = Date.now()): boolean { return !!keptHome(key) && now - (held as any).at < HOME_FRESH_MS; }
/** Part of the home answered. `whole`: everything was asked and the shelves came — the ten minutes start. */
export function keepHome(key: string, part: Partial<KeptHome>, whole = false, now = Date.now()): void {
  listen();
  if (held?.key !== key) held = { key, at: 0, value: EMPTY };
  held.value = { ...held.value, ...part };
  if (whole) held.at = now;
}
export function forgetHome(): void { held = null; }
