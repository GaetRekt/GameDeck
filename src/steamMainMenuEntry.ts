/** « GameDeck Store » in Steam's Big Picture main menu (Steam / Guide button),
 * right under « Bibliothèque ».
 *
 * Why an earlier version never found the menu: Steam draws it from the shared JS context into
 * a separate « MainMenu » window, not into GameDeck's document. In Steam's client code
 * the menu is one React component (props ``loggedIn`` / ``menuOpen``) that maps item
 * objects ``{key, route, active, label, icon}`` to Steam's own route-item component
 * (the « library » item routes to the library, « store » to the store page…).
 *
 * We wrap that component on its React fiber and add ONE element of the very same
 * component type, cloned from the « library » item, with GameDeck's route: Steam draws
 * it, puts it in its controller navigation, highlights it on /gamedeck-store and opens
 * it with its own router (history push + side menus closed). Nothing else changes: if
 * Steam's structure is not recognised, nothing is inserted and the reason is reported.
 * Cost: one lookup at start, on window creation and every 15 s outside games; none in game.
 *
 * Other plugins wrap the same component (ROMDeck since its alpha.285, DeckLink). The check « am I the
 * outermost wrapper » made two plugins wrap over each other for ever, one layer each every 15 s: 398 layers in an
 * hour on a console, all of them called at each render of the menu. A wrapper is now looked for anywhere
 * in the chain (each plugin keeps what it wrapped under a key ending in « MainMenuOriginal »), and a wrapper of
 * GameDeck that is already in the chain is taken over — by a later check, or by the next version after an update —
 * instead of being wrapped again.
 */
import { cloneElement, createElement, isValidElement } from 'react';
import { getGamepadNavigationTrees } from '@decky/ui';
import { GAMEDECK_STORE_ROUTE } from './core/storeNavigation';
import { onGameActivity } from './core/gameActivity';
import { registerWorker } from './core/backgroundWorkers';
import { sanitizeFrontendError } from './core/frontendError';
import { tr } from './core/i18n';

import { storeHomeRouteItem } from './steamStoreRouteItem';

export const MAIN_MENU_ENTRY_KEY = 'gamedeck-store';
// The place is « Catalogue ». In Steam's main menu, the place alone —
// « Catalogue · GameDeck » was cut there without a theme (Steam's column is as wide as « Bibliothèque »); the Catalogue's own
// page still says « Catalogue · GameDeck » above its title. Read when the entry is drawn.
export const mainMenuEntryLabel = (): string => tr('Catalogue', 'Catalog');
const MARK = '__gamedeckMainMenuOriginal';
const LIVE = '__gamedeckMainMenuRender'; // on a wrapper: what the plugin instance that owns it now does with Steam's render
const CHAIN_MAX = 4096;
const RECHECK_MS = 15000;
const MISS_MAX_MS = 60000;

export type MainMenuEntryStatus = {
  enabled: boolean; windowFound: boolean; menuFound: boolean; patched: boolean; rendered: boolean;
  reason: string; scans: number; renders: number; patches: number; lastError: string; lastScanAt: number; wrappers: number;
};
let status: MainMenuEntryStatus = {
  enabled: false, windowFound: false, menuFound: false, patched: false, rendered: false,
  reason: 'disabled', scans: 0, renders: 0, patches: 0, lastError: '', lastScanAt: 0, wrappers: 0,
};
let notify: (() => void) | null = null;
const update = (patch: Partial<MainMenuEntryStatus>) => {
  const before = status;
  status = { ...status, ...patch };
  if (before.reason !== status.reason || before.rendered !== status.rendered || before.patched !== status.patched) notify?.();
};
export const mainMenuEntryStatus = (): MainMenuEntryStatus => ({ ...status });

/** Steam's popup windows that may host the main menu (MainMenu_uid…), plus our own. */
export function mainMenuDocuments(win: any = globalThis): Document[] {
  const out = new Set<Document>();
  const named = (name: unknown) => /^MainMenu/i.test(String(name || ''));
  try {
    win.g_PopupManager?.m_mapPopups?.forEach?.((popup: any, name: string) => {
      const doc = popup?.m_popup?.document || popup?.window?.document;
      if (doc && named(name)) out.add(doc);
    });
  } catch { /* popup manager internals changed */ }
  try {
    const nav = win.SteamUIStore?.m_GamepadNavigationManager ?? win.FocusNavController;
    for (const ctx of nav?.m_rgAllContexts ?? []) for (const tree of ctx?.m_rgGamepadNavigationTrees ?? []) {
      const doc = tree?.m_window?.document || tree?.m_Root?.m_element?.ownerDocument;
      if (doc && named(doc.title)) out.add(doc);
    }
  } catch { /* navigation internals changed */ }
  try {
    for (const tree of getGamepadNavigationTrees() || []) {
      const doc = (tree as any)?.m_Root?.m_element?.ownerDocument || (tree as any)?.Root?.Element?.ownerDocument;
      if (doc && named(doc.title)) out.add(doc);
    }
  } catch { /* old Decky */ }
  if (win.document) out.add(win.document); // some layouts keep the menu in the main window
  return [...out];
}

function fiberOf(el: Element): any {
  for (const key of Object.keys(el)) if (key.startsWith('__reactFiber$') || key.startsWith('__reactInternalInstance$')) return (el as any)[key];
  return null;
}

/** The menu list component: a function component with ``loggedIn`` and ``menuOpen`` props
 * above a ``role="menu"`` element. Returns null when Steam's structure differs. */
export function findMainMenuComponent(doc: Document): { fiber: any; host: Element } | null {
  let hosts: Element[] = [];
  try { hosts = Array.from(doc.querySelectorAll('[role="menu"]')); } catch { return null; }
  for (const host of hosts) {
    let fiber = fiberOf(host);
    for (let depth = 0; fiber && depth < 14; depth++, fiber = fiber.return) {
      const props = fiber.memoizedProps;
      if (typeof fiber.type === 'function' && props && typeof props === 'object' && 'menuOpen' in props && 'loggedIn' in props) {
        return { fiber, host };
      }
    }
  }
  return null;
}

/** The wrappers around Steam's menu component, outermost first, down to Steam's own function. ``complete`` is false
 * when the end was not reached: nothing is then concluded from the chain, and nothing is added to it. */
export function menuWrapperChain(type: any, max = CHAIN_MAX): { chain: any[]; complete: boolean } {
  const chain: any[] = [];
  let current = type;
  for (let i = 0; typeof current === 'function' && i < max; i++) {
    chain.push(current);
    let key = '';
    try { key = Object.keys(current).find((name) => name.endsWith('MainMenuOriginal')) || ''; } catch { key = ''; }
    if (!key) return { chain, complete: true };
    current = current[key];
  }
  return { chain, complete: typeof current !== 'function' };
}

const isElement = (value: any, key: string) => isValidElement(value) && (value as any).key === key;

function entryIcon() {
  // Same footprint as Steam's line icons (the item draws it in its icon box).
  return createElement('svg', { viewBox: '0 0 36 36', fill: 'none', stroke: 'currentColor', strokeWidth: 2.6,
    strokeLinecap: 'round', strokeLinejoin: 'round', width: '100%', height: '100%', 'aria-hidden': true },
  createElement('path', { d: 'M8 13h20l-2 15H10L8 13z' }),
  createElement('path', { d: 'M13 13v-2a5 5 0 0 1 10 0v2' }),
  createElement('path', { d: 'M15 21h6M18 18v6' }));
}

/** ``out`` = what Steam's menu component rendered; returns it with our item after « library ». */
export function withStoreEntry(out: any): { tree: any; inserted: boolean; reason: string } {
  if (!isValidElement(out)) return { tree: out, inserted: false, reason: 'menu_render_unrecognized' };
  const children = (out.props as any)?.children;
  const lists = Array.isArray(children) ? children : [children];
  const at = lists.findIndex((list: any) => Array.isArray(list) && list.some((x: any) => isElement(x, 'library')));
  if (at < 0) return { tree: out, inserted: false, reason: 'library_item_not_found' };
  const items: any[] = lists[at];
  if (items.some((x) => isElement(x, MAIN_MENU_ENTRY_KEY))) return { tree: out, inserted: true, reason: 'entry_rendered' };
  const index = items.findIndex((x) => isElement(x, 'library'));
  const library = items[index];
  const props = (library as any).props || {};
  if (typeof props.route !== 'string') return { tree: out, inserted: false, reason: 'library_item_shape_changed' };
  const entry = createElement(storeHomeRouteItem((library as any).type), {
    ...props, key: MAIN_MENU_ENTRY_KEY, route: GAMEDECK_STORE_ROUTE, active: 'if-within-route',
    routeState: undefined, label: mainMenuEntryLabel(), icon: entryIcon(),
  });
  const nextItems = [...items.slice(0, index + 1), entry, ...items.slice(index + 1)];
  const nextLists = lists.slice();
  nextLists[at] = nextItems;
  const tree = Array.isArray(children) ? cloneElement(out, undefined, ...nextLists) : cloneElement(out, undefined, nextItems);
  return { tree, inserted: true, reason: 'entry_rendered' };
}

type Patch = { fiber: any; original: (...a: any[]) => any; wrapped: (...a: any[]) => any; host: Element };

export function applySteamMainMenuEntry(win: any = globalThis, onChange?: () => void): { remove: () => void; recheck: () => void } {
  let stopped = false;
  let patch: Patch | null = null;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let misses = 0;
  let unregister: (() => void) | null = null;
  notify = onChange || null;
  update({ enabled: true, reason: 'waiting_for_main_menu', rendered: false, patched: false });

  const render = (out: any) => {
    if (stopped) return out;
    try {
      const result = withStoreEntry(out);
      if (result.inserted) { status.renders++; if (!status.rendered || status.reason !== 'entry_rendered') update({ rendered: true, reason: 'entry_rendered' }); }
      else if (status.reason !== result.reason) update({ rendered: false, reason: result.reason });
      return result.tree;
    } catch (e) {
      update({ lastError: sanitizeFrontendError(e).slice(0, 160), reason: 'entry_render_failed' });
      return out;
    }
  };
  const restore = () => {
    if (!patch) return;
    let onTop = false;
    for (const f of [patch.fiber, patch.fiber?.alternate]) if (f && f.type === patch.wrapped) { f.type = patch.original; onTop = true; }
    // Under another plugin's wrapper it cannot be taken out: it stays, does nothing, and can be taken over later.
    if (!onTop && (patch.wrapped as any)[LIVE] === render) (patch.wrapped as any)[LIVE] = null;
    patch = null;
  };
  const install = (found: { fiber: any; host: Element }) => {
    const current = found.fiber.type;
    const { chain, complete } = menuWrapperChain(current);
    update({ wrappers: Math.max(0, chain.length - 1) });
    if (!complete) { update({ patched: false, rendered: false, reason: 'menu_wrapper_chain_too_long' }); return; }
    // A wrapper of GameDeck already in the chain — its own under another plugin's, or the one a version before an
    // update left — is taken over: the chain does not grow.
    const own = chain.find((fn) => LIVE in fn && typeof fn[MARK] === 'function');
    if (own) {
      own[LIVE] = render;
      patch = { fiber: found.fiber, original: own[MARK], wrapped: own, host: found.host };
      update({ patched: true, reason: status.rendered ? 'entry_rendered' : 'entry_ready' });
      return;
    }
    // A wrapper left on top by an earlier version is replaced, never wrapped twice.
    const original = current?.[MARK] || current;
    const wrapped: any = function GameDeckMainMenu(this: any, props: any) {
        const out = original.call(this, props);
        const live = wrapped[LIVE];
        return typeof live === 'function' ? live(out) : out;
    };
    wrapped[MARK] = original;
    wrapped[LIVE] = render;
    try { Object.defineProperty(wrapped, 'name', { value: original.name || 'GameDeckMainMenu' }); } catch {}
    for (const f of [found.fiber, found.fiber.alternate]) if (f) f.type = wrapped;
    patch = { fiber: found.fiber, original, wrapped, host: found.host };
    update({ patched: true, patches: status.patches + 1, wrappers: chain.length - (original === current ? 0 : 1), reason: status.rendered ? 'entry_rendered' : 'entry_ready' });
  };
  const inPlace = () => {
    if (!patch || !patch.host.isConnected || (patch.wrapped as any)[LIVE] !== render) return false;
    const { chain } = menuWrapperChain(patch.fiber.type);
    status.wrappers = Math.max(0, chain.length - 1); // in the diagnostic: a number that keeps growing is two plugins wrapping over each other
    return chain.includes(patch.wrapped);
  };
  const worker = registerWorker('steam-menu-entry', 'pause', 'keeps the Catalog entry in the menu of Steam');
  const scan = () => {
    timer = undefined;
    if (stopped) return;
    const held = worker.held();
    if (!held) {
      try {
        if (!inPlace()) {
          restore();
          status.scans++; worker.ran();
          const docs = mainMenuDocuments(win);
          const menuWindow = docs.some((d) => /^MainMenu/i.test(String(d.title || '')));
          let found: { fiber: any; host: Element } | null = null;
          for (const doc of docs) { found = findMainMenuComponent(doc); if (found) break; }
          update({ windowFound: menuWindow, menuFound: !!found, lastScanAt: Date.now(),
            ...(found ? {} : { patched: false, rendered: false, reason: menuWindow ? 'menu_component_unrecognized' : 'waiting_for_main_menu' }) });
          if (found) install(found);
        }
      } catch (e) {
        update({ lastError: sanitizeFrontendError(e).slice(0, 160), reason: 'scan_failed' });
      }
    }
    // Steam's menu not recognised (a Steam update can change it): the search spaces itself out, up to one minute,
    // instead of running every 15 s for ever. A new menu window, the end of a game or « Rechercher » look at once.
    misses = patch ? 0 : misses + 1;
    if (!stopped && !held) timer = setTimeout(scan, patch ? RECHECK_MS : Math.min(MISS_MAX_MS, 2000 * misses));
  };
  const soon = (delay = 300) => { if (stopped) return; if (timer !== undefined) clearTimeout(timer); timer = setTimeout(scan, delay); };
  try {
    const handle = win.g_PopupManager?.AddPopupCreatedCallback?.((popup: any) => {
      try { if (/^MainMenu/i.test(String(popup?.GetName?.() ?? popup?.m_strName ?? ''))) soon(); } catch {}
    });
    unregister = () => { try { handle?.Unregister?.(); } catch {} };
  } catch { unregister = null; }
  // In game: no timer at all; back in Steam: one immediate check.
  const offGame = onGameActivity((running) => {
    if (running) { if (timer !== undefined) clearTimeout(timer); timer = undefined; } else soon(0);
  });
  soon(0);
  return {
    recheck: () => soon(0),
    remove: () => {
      stopped = true; worker.stop();
      if (timer !== undefined) clearTimeout(timer);
      timer = undefined;
      offGame(); unregister?.();
      restore();
      notify = null;
      update({ enabled: false, patched: false, rendered: false, reason: 'disabled' });
    },
  };
}
