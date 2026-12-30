import { steamFocusTargets } from './steamFocus';

/**
 * ↑/↓ hand-offs between a GameDeck block and Steam, resolved from what is DRAWN.
 *
 * Steam's own ↑/↓ follows the order of its navigation tree, which is not the screen order
 * as soon as a plugin injects content (on a game page the GameDeck row sat
 * above Jouer and ↓ jumped from it to the tabs; on Downloads ↓ never reached Programmé).
 * Candidates come from Steam's navigation tree when it is reachable (only controls Steam
 * can really focus), from the DOM otherwise.
 */
const FOCUSABLE = 'button,[role="button"],[tabindex],a[href],input,select,.Focusable';
const SKIP_TAGS = new Set(['STYLE', 'SCRIPT', 'svg']);

export function visibleRect(el: HTMLElement): DOMRect | null {
  try {
    if (SKIP_TAGS.has(el.tagName) || el.getAttribute('aria-hidden') === 'true') return null;
    if (el.getAttribute('tabindex') === '-1' && !el.classList.contains('Focusable')) return null;
    const r = el.getBoundingClientRect();
    if (r.width < 8 || r.height < 8) return null;
    const s = el.ownerDocument.defaultView?.getComputedStyle(el);
    if (s && (s.display === 'none' || s.visibility === 'hidden' || Number(s.opacity || 1) === 0)) return null;
    return r;
  } catch { return null; }
}

/** Outermost DOM focusables only (a button inside a focusable card is the same stop). */
function domCandidates(doc: Document, root: ParentNode): HTMLElement[] {
  const out: HTMLElement[] = [];
  for (const el of Array.from(root.querySelectorAll<HTMLElement>(FOCUSABLE))) {
    if (!visibleRect(el)) continue;
    let parent = el.parentElement, nested = false;
    while (parent && parent !== doc.body) {
      if (parent.matches(FOCUSABLE) && visibleRect(parent)) { nested = true; break; }
      parent = parent.parentElement;
    }
    if (!nested) out.push(el);
  }
  return out;
}

export type EdgeOptions = {
  /** Only consider controls inside this element (e.g. the Downloads route frame). */
  scope?: HTMLElement | null;
  /** Controls to ignore (the GameDeck block itself, Steam's top bar…). */
  skip?: (el: HTMLElement) => boolean;
};

/** Steam controls drawn below (dir=1) or above (dir=-1) ``origin``, same column, nearest first. */
export function drawnNeighbours(origin: HTMLElement, dir: 1 | -1, opts: EdgeOptions = {}): HTMLElement[] {
  const doc = origin.ownerDocument;
  const view = doc.defaultView;
  const vw = view?.innerWidth || 1920, vh = view?.innerHeight || 1080;
  const p = origin.getBoundingClientRect();
  const nav = steamFocusTargets(doc, vh * 0.45);
  const pool = (nav || domCandidates(doc, opts.scope || doc)).filter((el) => !opts.scope || opts.scope.contains(el));
  const scored: { el: HTMLElement; score: number }[] = [];
  for (const el of pool) {
    if (origin.contains(el) || el.contains(origin) || opts.skip?.(el)) continue;
    const r = visibleRect(el);
    if (!r) continue;
    const overlap = Math.min(r.right, p.right) - Math.max(r.left, p.left);
    if (overlap <= 0 && Math.abs(r.left - p.left) > vw * 0.25) continue;   // far side menus
    const gap = dir > 0 ? r.top - p.bottom : p.top - r.bottom;
    if (gap < -4) continue;
    scored.push({ el, score: Math.max(0, gap) * 4 + Math.abs(r.left - p.left) });
  }
  return scored.sort((a, b) => a.score - b.score).map((x) => x.el);
}

export function drawnNeighbour(origin: HTMLElement, dir: 1 | -1, opts: EdgeOptions = {}): HTMLElement | null {
  return drawnNeighbours(origin, dir, opts)[0] || null;
}

export function sameStop(a: HTMLElement | null, b: HTMLElement | null): boolean {
  return !!a && !!b && (a === b || a.contains(b) || b.contains(a));
}
