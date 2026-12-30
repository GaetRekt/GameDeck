import { getGamepadNavigationTrees } from '@decky/ui';
import { sideMenuCovers } from './steamWindowFront';

/**
 * Move Steam's gamepad focus to a DOM element that belongs to a Steam navigation node.
 * Steam's nav-node API first (BTakeFocus), DOM focus as a fallback. Used only for explicit,
 * user-initiated hand-offs (never on timers or re-renders).
 */
function navRoots(): any[] | null {
  let trees: any[] = [];
  try { trees = getGamepadNavigationTrees() || []; } catch { return null; }
  const roots = trees.map((t: any) => t?.m_Root || t?.Root).filter(Boolean);
  return roots.length ? roots : null;
}
const elementOf = (n: any): HTMLElement | null => n?.m_element || n?.Element || null;
const childrenOf = (n: any): any[] => n?.m_rgChildren || n?.Children || [];

export function findNavNode(el: HTMLElement): any {
  const roots = navRoots();
  if (!roots) return null;
  const seen = new Set<any>();
  const stack: any[] = [...roots];
  let budget = 20000;
  while (stack.length && budget-- > 0) {
    const n = stack.pop();
    if (!n || seen.has(n)) continue;
    seen.add(n);
    if (elementOf(n) === el) return n;
    for (const c of childrenOf(n)) stack.push(c);
  }
  return null;
}

/**
 * Elements Steam can really focus, as drawn on screen. Returns null when Steam's
 * navigation trees are not reachable (tests, old Decky) so callers fall back to the DOM.
 * Every "row sized" node is kept (sections, rows, buttons): callers try them nearest first
 * and Steam itself says which one can hold the focus.
 */
export function steamFocusTargets(doc: Document, maxHeight: number): HTMLElement[] | null {
  const roots = navRoots();
  if (!roots) return null;
  const out: HTMLElement[] = [];
  const seen = new Set<any>();
  const seenElements = new Set<HTMLElement>();
  const fits = (el: HTMLElement | null) => {
    if (!el || el.ownerDocument !== doc || !el.isConnected) return false;
    try { const r = el.getBoundingClientRect(); return r.width >= 8 && r.height >= 8 && r.height <= maxHeight; } catch { return false; }
  };
  const walk = (n: any, depth: number) => {
    if (!n || seen.has(n) || depth > 60 || seen.size > 20000) return;
    seen.add(n);
    const el = elementOf(n);
    // Steam can expose the same DOM stop through more than one navigation node/tree.
    // Keep candidates unique so takeFirstSteamFocus(max=6) does not waste its budget
    // retrying one refused element and miss the next actually-focusable neighbour.
    if (fits(el) && !seenElements.has(el as HTMLElement)) {
      seenElements.add(el as HTMLElement);
      out.push(el as HTMLElement);
    }
    for (const c of childrenOf(n)) walk(c, depth + 1);
  };
  for (const r of roots) walk(r, 0);
  return out;
}

/**
 * Move Steam's gamepad focus to ``el`` (nav-node API first).
 * ``strict``: succeed only when a Steam navigation node took the focus. A bare DOM
 * ``focus`` on an element outside Steam's graph leaves the controller highlight where it
 * was; a caller that cancels Steam's own move on a false success freezes the cursor
 * (↓ on the Downloads page did nothing).
 */
export function takeSteamFocus(el: HTMLElement | null, strict = false): boolean {
  if (!el || sideMenuCovers(el.ownerDocument)) return false; // Never against an open Steam menu (freezes).
  let target: HTMLElement | null = el;
  for (let i = 0; target && i < 8; i++, target = target.parentElement) {
    const node = findNavNode(target);
    if (!node) continue;
    // Steam answers false for a node that cannot hold focus (an empty « À suivre »
    // section…). Counting that as a success cancelled Steam's own move: trapped cursor.
    try { if (typeof node.BTakeFocus === 'function') return node.BTakeFocus(3) !== false; } catch { return false; }
    try { if (typeof node.TakeFocus === 'function') { node.TakeFocus(3); return true; } } catch { return false; }
    break;
  }
  // Strict callers cancel Steam's navigation on success: a bare DOM focus() is never proof
  // that Steam's cursor moved (with or without a reachable navigation tree).
  if (strict) return false;
  try { el.focus({ preventScroll: false }); return true; } catch { return false; }
}


function relation(a: Element | null, b: Element | null): boolean {
  return !!a && !!b && (a === b || a.contains(b) || b.contains(a));
}

/**
 * Controller hand-off into injected GameDeck controls.
 *
 * Some Steam builds draw Decky/React buttons correctly but don't expose the injected
 * button through getGamepadNavigationTrees() on the first frame. In that specific case
 * strict BTakeFocus() fails and letting Steam continue sends ↑ to the Downloads toolbar.
 * Try the Steam graph first, then a DOM focus fallback, but count the fallback as success
 * only when the observable focus really moved to the target.
 */
function observableFocus(el: HTMLElement): boolean {
  const doc=el.ownerDocument;
  try {
    const gp=Array.from(doc.querySelectorAll<HTMLElement>('.gpfocus')).filter(x=>x.isConnected);
    if(gp.length)return gp.some(x=>relation(x,el));
  } catch {}
  return doc.activeElement===el||!!doc.activeElement&&el.contains(doc.activeElement);
}

export function takeVerifiedSteamFocus(el: HTMLElement | null): boolean {
  if (!el) return false;
  // An ancestor can accept BTakeFocus while choosing another child (the sidebar).
  if(sideMenuCovers(el.ownerDocument))return false;
  takeSteamFocus(el,true);
  if(observableFocus(el))return true;
  try { el.focus({ preventScroll:false }); } catch { return false; }
  return observableFocus(el);
}

/** Try the candidates in order; true as soon as Steam accepted a navigation node. */
export function takeFirstSteamFocus(candidates: HTMLElement[], max = 6): boolean {
  for (const el of candidates.slice(0, max)) if (takeSteamFocus(el, true)) return true;
  return false;
}

/** Same as above, but require observable focus ownership instead of trusting BTakeFocus(). */
export function takeFirstVerifiedSteamFocus(candidates: HTMLElement[], max = 6): boolean {
  for (const el of candidates.slice(0, max)) if (takeVerifiedSteamFocus(el)) return true;
  return false;
}
