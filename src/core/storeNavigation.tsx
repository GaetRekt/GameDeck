/** Dedicated full-screen Steam route for the GameDeck Store.
 * No Steam shell/menu monkey-patching is required for the supported route.
 * Loaded with Steam: only the routes, the rubrics and who asked for what. The rail and the styles are with the screens (storeTabs).
 */
import { Navigation } from '@decky/ui';
import { storeView } from './storeViewPolicy';
export { installedStoreRoute } from './storeViewPolicy';
import { tr } from './i18n';

export const GAMEDECK_STORE_ROUTE = '/gamedeck-store';
/** The Catalogue's settings full screen (the kit's CxRailPage, as ConsoleDeck's): their own route, B back where they were
 * opened from (the page existed, no route led to it). */
export const GAMEDECK_SETTINGS_ROUTE = '/gamedeck-settings';
export function openFullscreenSettings(): boolean {
  try { Navigation.Navigate(GAMEDECK_SETTINGS_ROUTE); (Navigation as any).CloseSideMenus?.(); return true; } catch { return false; }
}
let pendingEntry: string | null = null;
let requestedEntry = {serial: 0, view: 'catalog-discovery'};
const entryListeners = new Set<() => void>();
export const requestedStoreEntry = () => requestedEntry;
export function subscribeStoreEntry(listener: () => void) {entryListeners.add(listener);return () => {entryListeners.delete(listener);};}
/** Prepare one user activation; Steam's native menu remains responsible for navigation. */
export function prepareRequestedStoreEntry(view = 'catalog-discovery') {
  const next = storeView(view);pendingEntry = next;
  requestedEntry = {serial: requestedEntry.serial + 1, view: next};
  for (const listener of entryListeners) listener();
  if (typeof window !== 'undefined') window.dispatchEvent(new CustomEvent('gamedeck-open-store-entry', {detail: {view: next}}));
}
export function consumeRequestedStoreEntry(defaultView = 'catalog-discovery'): string {
  const view = pendingEntry; pendingEntry = null;
  return view ? storeView(view) : defaultView;
}
/** Native Quick Access tab -> supported Store route, with an optional initial subpage.
 * Uses the same route as the standard Decky button, never hooks Steam's main menu. */
export function openRequestedStoreEntry(view = 'catalog-discovery'): boolean {
  try {
    if (view === 'library-manager') {Navigation.Navigate('/gamedeck');(Navigation as any).CloseSideMenus?.();return true;}
    prepareRequestedStoreEntry(view);
    Navigation.Navigate(GAMEDECK_STORE_ROUTE);
    (Navigation as any).CloseSideMenus?.();
    return true;
  } catch { pendingEntry = null; return false; }
}

export const STORE_TABS = [
  // « Découvrir » is NovaHome's merged store; the Catalogue's first rubric is « Sélection »
  { id: 'discover', label: tr('Sélection', 'Selection'), view: 'catalog-discovery' },
  // The place is « Catalogue »; its rubric of every game says what it holds, and the clients' rubric is
  // named in French
  { id: 'store', label: tr('Tous les jeux', 'All games'), view: 'catalog-alternative' },
  { id: 'downloads', label: tr('Téléchargements', 'Downloads'), view: 'downloads' },
  { id: 'launchers', label: tr('Clients tiers', 'Third-party clients'), view: 'community-launchers' },
] as const;

/** Deep detail views keep their parent tab; the fallback is Discover. */
export function storeTabIndex(view: string, previous = 0): number {
  if (view === 'community-launchers') return 3;
  if (view === 'catalog-discovery') return 0;
  if (view === 'catalog-alternative' || view === 'catalog') return 1;
  if (view === 'downloads' || view.startsWith('torrent:')) return 2;
  return previous >= 0 && previous < STORE_TABS.length ? previous : 0;
}

/** LB / RB (the console's template): the rubric before or after, none past either end — the rule of ui/charter.ts
 * (cxRubricStep: no wrap, as Steam's tabs), written here so that this module keeps importing nothing new — the open one
 * itself when there is none. */
export function nextStoreTab(view: string, direction: number, previous = 0): string {
  const current = storeTabIndex(view, previous), next = current + (direction < 0 ? -1 : 1);
  return STORE_TABS[next >= 0 && next < STORE_TABS.length ? next : current].view;
}

/** What LB / RB do on a screen of the full-screen Catalogue: on a game's sheet nothing (kit 4.1 CxSheet, as Découvrir's: a
 * sheet is no rubric, they never leave it nor empty the history of the page under it); elsewhere in the
 * store the rubric before or after; outside the store the screen's own handler. */
export function screenBumper<T>(sheet: boolean, storeMode: boolean, rubric: T, own: T | undefined): T | undefined {
  return sheet ? undefined : storeMode ? rubric : own;
}

export function exitFullscreenStore() {
  try { if (typeof (Navigation as any).NavigateBack === 'function') (Navigation as any).NavigateBack();
    else Navigation.Navigate('/library'); } catch { /* Keep the full-screen page usable if Steam changes routes. */ }
}

export function openFullscreenStore(fallback?: () => void): boolean {
  const opened = openRequestedStoreEntry('catalog-discovery');
  if (!opened) fallback?.();return opened;
}
