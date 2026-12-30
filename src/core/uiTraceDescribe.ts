import { getGamepadNavigationTrees } from '@decky/ui';

/**
 * human-readable description of what is on screen (Steam + GameDeck).
 *
 * Read-only: no focus change, no style change, no DOM write. Everything is computed on
 * demand (a controller press, a route change, a report) and bounded in size.
 */
export const BUTTON_NAMES: Record<number, string> = {
  1: 'A', 2: 'B', 3: 'X', 4: 'Y', 5: 'L1', 6: 'R1', 7: 'L2', 8: 'R2', 9: '↑', 10: '↓', 11: '←', 12: '→',
  13: 'Select/View', 14: 'Start/☰', 15: 'L3', 16: 'R3', 27: 'Steam', 28: 'QAM(…)',
};

/** Markers of GameDeck-owned DOM (Steam page injections, Downloads, overlays, QAM screens). */
const GAMEDECK_SCOPE = '[data-gamedeck-downloads-panel],[data-gamedeck-downloads-route],.gd-managed-details-root,.gamedeck-play-shell,'
  + '[data-gamedeck-native-managed-strip],[id^="gamedeck-"],[data-gamedeck-steam-native-v2-realm],.gamedeck-steam-downloads,[data-gamedeck-linear-actions]';
const FOCUSABLE = 'button,[role="button"],[tabindex],a[href],input,select,textarea,.Focusable';

const clip = (v: any, n: number) => { const s = String(v ?? '').replace(/\s+/g, ' ').trim(); return s.length > n ? s.slice(0, n - 1) + '…' : s; };

export function ownerOf(el: Element | null): 'GameDeck' | 'Steam' {
  try { return el?.closest?.(GAMEDECK_SCOPE) ? 'GameDeck' : 'Steam'; } catch { return 'Steam'; }
}

/** Short CSS-like identity: tag#id.class1.class2 (hashed Steam classes shortened). */
export function selectorOf(el: Element | null): string {
  if (!el) return '∅';
  const cls = Array.from(el.classList || []).filter((c) => c !== 'gpfocus' && c !== 'gpfocuswithin').slice(0, 3)
    .map((c) => (/^[_a-z0-9]{6,}$/i.test(c) && /\d/.test(c) && !c.startsWith('gd-') ? c.slice(0, 8) : c));
  return `${el.tagName.toLowerCase()}${el.id ? '#' + el.id : ''}${cls.length ? '.' + cls.join('.') : ''}`;
}

export function labelOf(el: Element | null): string {
  if (!el) return '';
  const h = el as HTMLElement;
  const tag = h.tagName?.toUpperCase?.() || '';
  // Diagnostics are exportable to a phone as a diagnostic report. Never serialize the current value
  // of form controls: it can be an IGDB token, qBittorrent password, source URL or path.
  // Keep only semantic metadata that helps identify the focused control.
  if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') {
    const semantic = h.getAttribute?.('aria-label') || h.getAttribute?.('title') || h.getAttribute?.('placeholder')
      || h.getAttribute?.('name') || (tag === 'INPUT' ? h.getAttribute?.('type') : '') || tag.toLowerCase();
    return `${clip(semantic || tag.toLowerCase(), 40)} · <valeur masquée>`;
  }
  const named = h.getAttribute?.('aria-label') || h.getAttribute?.('title');
  if (named) return clip(named, 48);
  // Containers: their own short text only, not the whole page below them.
  if (h.childElementCount > 6) return `${clip(h.innerText || '', 28)} [conteneur ${h.childElementCount}]`;
  return clip(h.innerText ?? h.textContent ?? '', 48);
}

export function rectOf(el: Element | null): { x: number; y: number; w: number; h: number } | null {
  try { const r = el!.getBoundingClientRect(); return { x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height) }; }
  catch { return null; }
}

export function visible(el: Element | null): boolean {
  try {
    const r = el!.getBoundingClientRect(); if (r.width < 4 || r.height < 4) return false;
    const s = (el as HTMLElement).ownerDocument.defaultView?.getComputedStyle(el as HTMLElement);
    return !(s && (s.display === 'none' || s.visibility === 'hidden' || Number(s.opacity || 1) === 0));
  } catch { return false; }
}

/** One line describing an element: owner, selector, label, geometry. */
export function describe(el: Element | null): string {
  if (!el) return '∅ (aucun)';
  const r = rectOf(el);
  return `${ownerOf(el)} ${selectorOf(el)} «${labelOf(el)}»${r ? ` @${r.x},${r.y} ${r.w}×${r.h}` : ''}`;
}

/** Steam's focused element: the gamepad highlight class first, DOM focus otherwise. */
export function focusedElement(doc: Document | null): Element | null {
  if (!doc) return null;
  try {
    const all = Array.from(doc.querySelectorAll('.gpfocus')).filter((el) => el.isConnected && visible(el));
    return all[all.length - 1] || doc.activeElement || null;
  } catch { return null; }
}

type NavIndex = { elements: Set<Element>; parentOf: Map<Element, Element | null>; childrenOf: Map<Element, Element[]> } | null;

/** One walk over Steam's navigation trees (bounded); null when not reachable. */
export function navIndex(doc: Document): NavIndex {
  let trees: any[] = [];
  try { trees = getGamepadNavigationTrees() || []; } catch { return null; }
  const roots = trees.map((t: any) => t?.m_Root || t?.Root).filter(Boolean);
  if (!roots.length) return null;
  const elements = new Set<Element>(), parentOf = new Map<Element, Element | null>(), childrenOf = new Map<Element, Element[]>();
  const seen = new Set<any>();
  const walk = (n: any, parentEl: Element | null, depth: number) => {
    if (!n || seen.has(n) || depth > 60 || seen.size > 20000) return;
    seen.add(n);
    const el: Element | null = n.m_element || n.Element || null;
    const own = el && el.ownerDocument === doc ? el : null;
    if (own) {
      elements.add(own); parentOf.set(own, parentEl);
      if (parentEl) { const xs = childrenOf.get(parentEl) || []; xs.push(own); childrenOf.set(parentEl, xs); }
    }
    for (const c of n.m_rgChildren || n.Children || []) walk(c, own || parentEl, depth + 1);
  };
  for (const r of roots) walk(r, null, 0);
  return { elements, parentOf, childrenOf };
}

/** Screen map: every visible focusable stop, top to bottom, owner + focus marker. */
export function screenMap(doc: Document, max = 140): string[] {
  const view = doc.defaultView;
  const vw = view?.innerWidth || 0, vh = view?.innerHeight || 0;
  const idx = navIndex(doc);
  const focus = focusedElement(doc);
  let pool: Element[] = idx ? Array.from(idx.elements) : Array.from(doc.querySelectorAll(FOCUSABLE));
  // Geometry first (cheap), computed style only for what is inside the viewport.
  const rects = new Map<Element, { x: number; y: number; w: number; h: number }>();
  pool = pool.filter((el) => {
    const r = rectOf(el);
    if (!r || r.w < 4 || r.h < 4 || r.y + r.h <= 0 || r.y >= vh || r.x + r.w <= 0 || r.x >= vw || r.h > vh * 0.6) return false;
    if (!visible(el)) return false;
    rects.set(el, r); return true;
  });
  pool.sort((a, b) => { const ra = rects.get(a)!, rb = rects.get(b)!; return ra.y - rb.y || ra.x - rb.x; });
  const lines = [`écran ${vw}×${vh} · source des contrôles : ${idx ? 'arbre de navigation Steam' : 'DOM (arbre Steam inaccessible)'} · focus = ◀`];
  for (const el of pool.slice(0, max)) {
    const r = rects.get(el)!;
    const mark = focus && (el === focus || el.contains(focus)) ? '  ◀ FOCUS' : '';
    lines.push(`y${String(r.y).padStart(5)} x${String(r.x).padStart(5)} ${String(r.w).padStart(4)}×${String(r.h).padEnd(4)} ${ownerOf(el).padEnd(8)} ${selectorOf(el)} «${labelOf(el)}»${mark}`);
  }
  if (pool.length > max) lines.push(`… ${pool.length - max} ${(pool.length - max)>1?'contrôles':'contrôle'} de plus`);
  return lines;
}

/** Steam's navigation order around the focus: ancestors, then siblings in tree order. */
export function navAround(doc: Document): string[] {
  const idx = navIndex(doc);
  const focus = focusedElement(doc);
  if (!idx) return ['arbre de navigation Steam inaccessible'];
  if (!focus) return ['aucun focus Steam'];
  let node: Element | null = focus;
  while (node && !idx.elements.has(node)) node = node.parentElement;
  if (!node) return [`focus hors de l’arbre Steam : ${describe(focus)}`];
  const chain: Element[] = [];
  for (let p: Element | null | undefined = node; p && chain.length < 12; p = idx.parentOf.get(p)) chain.unshift(p);
  const out = chain.map((el, i) => `${'  '.repeat(i)}${i === chain.length - 1 ? '▶ ' : ''}${describe(el)}`);
  const parent = idx.parentOf.get(node);
  const siblings = parent ? idx.childrenOf.get(parent) || [] : [];
  if (siblings.length > 1) {
    out.push(`ordre Steam des voisins (${siblings.length}) — ↑/↓ natif suit CET ordre, pas l’écran :`);
    siblings.slice(0, 30).forEach((el, i) => out.push(`  ${String(i + 1).padStart(2)}. ${el === node ? '▶ ' : ''}${describe(el)}`));
  }
  return out;
}

/** GameDeck blocks currently drawn, with their geometry (where GameDeck sits on screen). */
export function gameDeckBlocks(doc: Document): string[] {
  try {
    return Array.from(doc.querySelectorAll(GAMEDECK_SCOPE)).filter((el) => !el.parentElement?.closest(GAMEDECK_SCOPE) && visible(el))
      .slice(0, 20).map((el) => describe(el));
  } catch { return []; }
}
