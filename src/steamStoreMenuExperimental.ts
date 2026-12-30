/** Opt-in « GameDeck Store » entry in Steam's Big Picture main menu.
 * Delegated to steamMainMenuEntry.ts (a native Steam menu item in the separate
 * MainMenu window). The read-only helpers below (label anchor, mutation filter, CEF
 * probe) stay for diagnostics and their smoke tests; nothing is injected as HTML.
 */
import { executeInTab } from '@decky/api';
import { applySteamMainMenuEntry, mainMenuEntryStatus } from './steamMainMenuEntry';

const CLASS = 'gamedeck-steam-menu-experimental';
const LABELS = {
  home: /^(?:Accueil|Home)$/i,
  library: /^(?:Bibliothèque|Library)$/i,
  store: /^(?:Magasin|Store)$/i,
  friends: /^(?:Contacts et chat|Friends\s*(?:&|and)\s*Chat)$/i,
};
type MenuStructure = {
  documentReady: string; visibleRows: number; candidates: number;
  actionableRows: number; storeRows: number; libraryRows: number;
  commonParent: boolean; nativeFocusable: boolean; iframeCount: number;
  sampledTags: string[];
};
type CompletedMenuProbe = {
  requestId: number; target: 'found' | 'unavailable' | 'no_labels' | 'timeout';
  matchedLabels: number; scheduledAt: number; startedAt: number; checkedAt: number;
  structure: MenuStructure | null;
};
type Status = {
  enabled: boolean; inserted: boolean; visible: boolean;
  reason: string; scans: number; detachments: number; matchedLabels: number;
  lastScanAt: number; lastInsertAt: number;
  mainMenuTarget: 'not_checked' | 'scheduled' | 'checking' | 'found' | 'unavailable' | 'no_labels' | 'timeout';
  mainMenuMatchedLabels: number; mainMenuCheckedAt: number; mainMenuProbeAttempts: number; mainMenuProbeStartedAt: number;
  mainMenuProbeState: 'idle' | 'scheduled' | 'checking' | 'completed' | 'cancelled';
  mainMenuRequestId: number; mainMenuScheduledAt: number;
  mainMenuCompletedAt: number; mainMenuLastResult: CompletedMenuProbe | null;
  mainMenuCancelReason: '' | 'superseded' | 'unload'; mainMenuCancelledAt: number; mainMenuStructure: MenuStructure | null;
};
let status: Status = {
  enabled: false, inserted: false, visible: false, reason: 'disabled', scans: 0,
  detachments: 0, matchedLabels: 0, lastScanAt: 0, lastInsertAt: 0,
  mainMenuTarget: 'not_checked', mainMenuMatchedLabels: 0, mainMenuCheckedAt: 0,
  mainMenuProbeAttempts: 0, mainMenuProbeStartedAt: 0,
  mainMenuProbeState: 'idle', mainMenuRequestId: 0, mainMenuScheduledAt: 0,
  mainMenuCompletedAt: 0, mainMenuLastResult: null,
  mainMenuCancelReason: '', mainMenuCancelledAt: 0, mainMenuStructure: null,
};
let lastStatusEvent = 0;
let manualProbe: (() => void) | null = null;
/** Manual « Rechercher le menu Steam maintenant »: immediate recheck of the entry and,
 * while it is not displayed, one bounded read-only CEF diagnostic. No recurring timer. */
export function requestSteamMenuProbe(): boolean {
  if (!manualProbe) return false;
  manualProbe();
  return true;
}
export function steamStoreMenuStatus(): Status & { mainMenuEntry: ReturnType<typeof mainMenuEntryStatus> } {
  return { ...status, mainMenuEntry: mainMenuEntryStatus() };
}
function statusChange(patch: Partial<Status>): void {
  const previous = status;
  status = { ...status, ...patch };
  const now = Date.now();
  // Do not rerender the Store every time an idle Steam DOM event is inspected.
  const changed = previous.enabled !== status.enabled || previous.inserted !== status.inserted
    || previous.visible !== status.visible || previous.reason !== status.reason
    || previous.mainMenuTarget !== status.mainMenuTarget
    || previous.mainMenuMatchedLabels !== status.mainMenuMatchedLabels
    || previous.mainMenuProbeState !== status.mainMenuProbeState
    || previous.mainMenuLastResult !== status.mainMenuLastResult;
  if (typeof window !== 'undefined' && (changed || now - lastStatusEvent > 15000)) {
    lastStatusEvent = now;
    window.dispatchEvent(new Event('gamedeck-steam-menu-state'));
  }
}

/** Decky exposes a way to evaluate a *read-only* probe in the MainMenu CEF tab,
 * which is different from GameDeck's SP document. Never add arbitrary DOM
 * elements there before the native React focus contract has been verified. */
const MAIN_MENU_READ_ONLY_PROBE = `(() => {
  // The probe never returns titles, user names, URLs, IDs or raw HTML.
  // It records only bounded structural counts so the diagnostic can be shared.
  const regex = [
    /^(?:Accueil|Home)$/i,
    /^(?:Bibliothèque|Library)$/i,
    /^(?:Magasin|Store)$/i,
    /^(?:Contacts et chat|Friends\\s*(?:&|and)\\s*Chat)$/i
  ];
  const found = [[], [], [], []];
  const nodes = document.querySelectorAll('button, [role="menuitem"], [data-focusable], [class*="MenuItem"], div, span');
  let candidates = 0, visibleRows = 0, actionableRows = 0;
  const sampledTags = [];
  for (let j = nodes.length - 1; j >= 0; j--) {
    const el = nodes[j];
    const value = String(el.textContent || '').replace(/\\s+/g, ' ').trim();
    if (!value || value.length > 65) continue;
    let matched = -1;
    for (let i = 0; i < regex.length; i++) if (regex[i].test(value)) {matched = i; break;}
    if (matched < 0) continue;
    candidates++;
    if (found[matched].length < 20) found[matched].push(el);
    if (sampledTags.length < 8) sampledTags.push(String(el.tagName || '').toLowerCase().slice(0, 12));
    const style = window.getComputedStyle(el);
    const rect = el.getBoundingClientRect();
    const visible = rect.width > 0 && rect.height > 0 && style.display !== 'none' && style.visibility !== 'hidden';
    if (visible) visibleRows++;
    if (el.closest('button, a, [role="menuitem"], [tabindex], [data-focusable]')) actionableRows++;
    if (candidates >= 120) break;
  }
  // Shared-ancestor signal only. Do not infer gamepad compatibility from this.
  let commonParent = false;
  for (const lib of found[1]) {
    for (const store of found[2]) {
      let ancestor = lib;
      for (let k = 0; ancestor && k < 8; k++, ancestor = ancestor.parentElement) {
        if (ancestor.contains(store) && found[0].some(x => ancestor.contains(x))) {
          commonParent = true; break;
        }
      }
      if (commonParent) break;
    }
    if (commonParent) break;
  }
  return {
    matchedLabels: found.filter(a => a.length).length,
    structure: {
      documentReady: String(document.readyState || 'unknown').slice(0, 16),
      visibleRows, candidates, actionableRows,
      storeRows: found[2].length, libraryRows: found[1].length,
      commonParent, nativeFocusable: actionableRows > 0,
      iframeCount: Math.min(99, document.querySelectorAll('iframe').length),
      sampledTags
    }
  };
})()`;

/** CEF can leave a backend executeInTab request pending when MainMenu is not
 * responsive. Always settle this explicit, user-triggered diagnostic within 5s.
 * A late backend response must not overwrite the timeout classification. */
let cancelActiveProbe: (() => void) | null = null;
export async function probeMainMenuTab(): Promise<{target: Status['mainMenuTarget']; labels: number; structure: MenuStructure | null}> {
  let timer: ReturnType<typeof setTimeout> | undefined;
  let cancel: (() => void) | null = null;
  try {
    const outcome = await Promise.race([
      Promise.resolve().then(() => executeInTab('MainMenu', false, MAIN_MENU_READ_ONLY_PROBE))
        .then(response => ({ kind: 'response' as const, response }),
              () => ({ kind: 'error' as const })),
      new Promise<{kind:'timeout'}>(resolve => {
        timer = setTimeout(() => resolve({ kind: 'timeout' }), 5000);
      }),
      // Unloading the plugin settles a pending probe at once (no timer left behind).
      new Promise<{kind:'cancelled'}>(resolve => {
        cancel = () => { if (timer !== undefined) { clearTimeout(timer); timer = undefined; } resolve({ kind: 'cancelled' }); };
        cancelActiveProbe = cancel;
      }),
    ]);
    if (outcome.kind === 'cancelled') return { target: 'not_checked', labels: 0, structure: null };
    if (outcome.kind === 'timeout') return { target: 'timeout', labels: 0, structure: null };
    if (outcome.kind !== 'response' || !outcome.response?.success) return { target: 'unavailable', labels: 0, structure: null };
    const response = outcome.response;
    const raw = typeof response.result === 'string' ? JSON.parse(response.result) : response.result;
    const labels = Math.max(0, Math.min(4, Number(raw?.matchedLabels || 0)));
    const v = raw?.structure;
    const safeNum = (x: unknown, cap = 120) => Math.max(0, Math.min(cap, Number.isFinite(Number(x)) ? Number(x) : 0));
    const structure: MenuStructure | null = v && typeof v === 'object' ? {
      documentReady: ['loading', 'interactive', 'complete'].includes(String(v.documentReady)) ? String(v.documentReady) : 'unknown',
      visibleRows: safeNum(v.visibleRows), candidates: safeNum(v.candidates),
      actionableRows: safeNum(v.actionableRows), storeRows: safeNum(v.storeRows, 20),
      libraryRows: safeNum(v.libraryRows, 20), commonParent: v.commonParent === true,
      nativeFocusable: v.nativeFocusable === true, iframeCount: safeNum(v.iframeCount, 99),
      sampledTags: Array.isArray(v.sampledTags) ? v.sampledTags.slice(0, 8).filter((x: unknown) => typeof x === 'string' && /^[a-z]{1,12}$/.test(x)) : [],
    } : null;
    return { target: labels ? 'found' : 'no_labels', labels, structure };
  } catch {
    return { target: 'unavailable', labels: 0, structure: null };
  } finally {
    if (timer !== undefined) clearTimeout(timer);
    if (cancelActiveProbe === cancel) cancelActiveProbe = null;
  }
}

function label(el: Element): string { return String(el.textContent || '').replace(/\s+/g, ' ').trim(); }
function parent(el: Element): Element | null { return el.parentElement; }
function isRow(el: Element, exp: RegExp): boolean { return exp.test(label(el)); }

/** Steam uses hashed divs and can append the main menu after large game/library
 * trees. Never limit the search to the first 14k nodes: the menu often comes last.
 * We first collect only small label-bearing elements, then validate the sibling
 * sequence under a shared ancestor before inserting anything.
 */
export function findStoreMenuAnchor(root: ParentNode): Element | null {
  const nodes = root.querySelectorAll('button, [role="menuitem"], [data-focusable], [class*="MenuItem"], div, span');
  const byKind: Record<string, Element[]> = { home: [], library: [], store: [], friends: [] };
  // Recent Steam overlays tend to be appended at the end of document.body.
  // This also covers menus after >14 000 other nodes without scanning all labels.
  for (let i = nodes.length - 1; i >= 0; i--) {
    const el = nodes[i];
    if (el.closest?.(`.${CLASS}`)) continue;
    const value = label(el);
    if (value.length > 65) continue;
    for (const [key, re] of Object.entries(LABELS)) {
      if (re.test(value)) { if (byKind[key].length < 36) byKind[key].push(el); break; }
    }
    // Continue collecting candidates: older hidden/inactive menus may also carry
    // the same four labels. Validate the real sibling relationship below.
  }
  status.matchedLabels = Object.values(byKind).filter(xs => xs.length).length;
  if (!(byKind.home.length && byKind.library.length && byKind.store.length && byKind.friends.length)) return null;
  for (const store of byKind.store) {
    let row: Element | null = store;
    for (let lift = 0; row && lift < 8; lift++, row = parent(row)) {
      const group = parent(row);
      if (!group || group.closest?.(`.${CLASS}`)) continue;
      const siblings = Array.from(group.children || []);
      const idx = siblings.indexOf(row);
      if (idx < 1) continue;
      // Separators/spacers are common between Steam menu rows. Skip them, but
      // never jump over another actionable row to reach Library.
      const preceding = siblings.slice(0, idx).reverse().find(el => {
        const text = label(el);
        return text.length > 0 && !/^[─━•|\s]+$/.test(text);
      });
      if (!preceding || !isRow(preceding, LABELS.library)) continue;
      if (siblings.some(el => isRow(el, LABELS.home)) && siblings.some(el => isRow(el, LABELS.friends))) return row;
      let ancestor: Element | null = group;
      for (let up = 0; ancestor && up < 5; up++, ancestor = parent(ancestor)) {
        const within = (el: Element) => {
          let n: Element | null = el;
          for (let depth = 0; n && depth < 14; depth++, n = parent(n)) if (n === ancestor) return true;
          return false;
        };
        if (byKind.home.some(within) && byKind.friends.some(within)) return row;
      }
    }
  }
  return null;
}

/** Avoid rescanning a large Steam document for unrelated art, badge or timer
 * changes. Menu opening adds/changes one of these short, localised labels. */
export function steamMenuMutationRelevant(changes: ArrayLike<MutationRecord>): boolean {
  const marker = /Bibliothèque|Library|Magasin|Contacts et chat|Friends\s*(?:&|and)\s*Chat|Accueil/i;
  for (const change of Array.from(changes)) {
    if (change.type === 'characterData') {
      if (marker.test(String(change.target.textContent || '').slice(0, 500))) return true;
    } else if (change.type === 'childList') {
      for (const node of Array.from(change.addedNodes || [])) {
        if (marker.test(String(node.textContent || '').slice(0, 500))) return true;
      }
    }
  }
  return false;
}

/** The « GameDeck Store » entry lives in Steam's real main menu (separate
 * MainMenu window, React item of Steam's own type: see steamMainMenuEntry.ts).
 * An earlier version watched GameDeck's own document with a body-wide MutationObserver for a
 * menu that is never drawn there: removed, with its per-mutation textContent cost.
 *
 * « Rechercher le menu Steam maintenant » rechecks the entry at once and, only while it
 * is not displayed, runs an earlier version’s read-only structural probe of the MainMenu CEF
 * tab once (5 s cap): the diagnostic then says whether Steam's menu was there at all. */
export function applyExperimentalSteamStoreMenu(): { remove: () => void } {
  let stopped = false;
  let probeGeneration = 0;
  let nextProbeRequestId = status.mainMenuRequestId;
  const changed = () => {
    const entry = mainMenuEntryStatus();
    statusChange({ enabled: entry.enabled, inserted: entry.rendered, visible: entry.rendered,
      reason: entry.reason, scans: entry.scans, lastScanAt: entry.lastScanAt });
  };
  statusChange({ enabled: true, inserted: false, visible: false, reason: 'waiting_for_main_menu' });
  const handle = applySteamMainMenuEntry(globalThis, changed);
  const probeStructure = () => {
    const now = Date.now();
    const superseded = status.mainMenuProbeState === 'checking';
    const generation = ++probeGeneration;
    const requestId = ++nextProbeRequestId;
    statusChange({ mainMenuTarget: 'checking', mainMenuProbeState: 'checking', mainMenuRequestId: requestId,
      mainMenuScheduledAt: now, mainMenuProbeStartedAt: now, mainMenuProbeAttempts: status.mainMenuProbeAttempts + 1,
      mainMenuCancelReason: superseded ? 'superseded' : '', mainMenuCancelledAt: superseded ? now : status.mainMenuCancelledAt });
    void probeMainMenuTab().then(result => {
      // A newer request or an unload wins; the last *completed* result is kept.
      if (stopped || generation !== probeGeneration) return;
      const checkedAt = Date.now();
      const completed: CompletedMenuProbe = { requestId, target: result.target as CompletedMenuProbe['target'],
        matchedLabels: result.labels, scheduledAt: now, startedAt: now, checkedAt, structure: result.structure };
      statusChange({ mainMenuTarget: result.target, mainMenuMatchedLabels: result.labels,
        mainMenuCheckedAt: checkedAt, mainMenuProbeState: 'completed', mainMenuStructure: result.structure,
        mainMenuCompletedAt: checkedAt, mainMenuLastResult: completed });
    });
  };
  const manual = () => {
    handle.recheck();
    if (!mainMenuEntryStatus().rendered) probeStructure();
  };
  manualProbe = manual;
  changed();
  return { remove: () => {
    stopped = true; probeGeneration++;
    cancelActiveProbe?.();
    if (status.mainMenuProbeState === 'checking' || status.mainMenuProbeState === 'scheduled') {
      statusChange({ mainMenuProbeState: 'cancelled', mainMenuTarget: 'not_checked',
        mainMenuCancelReason: 'unload', mainMenuCancelledAt: Date.now() });
    }
    handle.remove();
    if (manualProbe === manual) manualProbe = null;
    statusChange({ enabled: false, inserted: false, visible: false, reason: 'disabled' });
  } };
}
