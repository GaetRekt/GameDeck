/** The lines of a rail of the console's kit (CxRail) kept whole at the largest text: the Catalogue's column and the settings' one. The
 * name at the head of the rail is sized by the kit itself (CxPageHead). */
/** The smallest size a word of a line is written at to stay whole: the charter's floor. */
export const RAIL_FIT_FLOOR = 16;

/** The widest word of a box of words, laid out on one line (its soft hyphens unused): in px, 0 when nothing is drawn. */
function widestWord(el: HTMLElement): number {
  const doc = el.ownerDocument, was = el.style.whiteSpace, weight = el.style.fontWeight;
  el.style.whiteSpace = 'nowrap'; el.style.fontWeight = '700';   // as wide as when its rubric is open: the size never changes with the line
  let widest = 0;
  try {
    const walker = doc.createTreeWalker(el, 4 /* NodeFilter.SHOW_TEXT */);
    for (let node = walker.nextNode() as Text | null; node; node = walker.nextNode() as Text | null) {
      const words = /\S+/g;
      for (let m = words.exec(node.data); m; m = words.exec(node.data)) {
        const range = doc.createRange();
        range.setStart(node, m.index); range.setEnd(node, m.index + m[0].length);
        widest = Math.max(widest, range.getBoundingClientRect().width);
      }
    }
  } finally { el.style.whiteSpace = was; el.style.fontWeight = weight; }
  return widest;
}

/** A word of the rail too wide for it at the console's text size (« Catalogue », « Téléchargements » at 1.3, or in a wider font
 * than the theme's) is written smaller until it fits, never under RAIL_FIT_FLOOR; only past that floor does it break at a syllable,
 * with a hyphen, as the kit does. The lines keep one size between them. The size the kit gave is put back first, so that a wider
 * rail or a smaller text gets it back. */
export function fitRailWords(nav: HTMLElement | null) {
  if (!nav) return;
  const view = nav.ownerDocument.defaultView;
  // the size a box needs for its widest word, or null when it fits as the kit wrote it
  const need = (el: HTMLElement, room: number): number | null => {
    if (el.dataset.gdFitFrom === undefined) el.dataset.gdFitFrom = el.style.fontSize;
    el.style.fontSize = el.dataset.gdFitFrom;
    if (room <= 0) return null;
    const widest = widestWord(el), size = parseFloat(view?.getComputedStyle(el).fontSize || '0');
    const fit = widest > room && size > 0 ? Math.max(RAIL_FIT_FLOOR, Math.floor((size * room / widest) * 10) / 10 - 0.1) : null;
    // a word that fits goes to the next line whole (« Jeux et / lancement »), never cut to fill the line before
    el.style.hyphens = fit !== null && size > 0 && widest * fit / size > room ? '' : 'none';
    return fit;
  };
  // the lines all at one size: the smallest one of them needs
  const lines = Array.from(nav.querySelectorAll('[data-cx-rubric] > span > span:first-child')) as HTMLElement[];
  const sizes = lines.map((el) => need(el, el.parentElement?.clientWidth ?? 0)).filter((n): n is number => n !== null);
  if (sizes.length) { const size = `${Math.min(...sizes)}px`; for (const el of lines) el.style.fontSize = size; }
}

/** The rails drawn now, each with what stops its watch. */
const railsWatched = new Map<HTMLElement, () => void>();
/** The callback ref of what holds a rail of the kit's (CxRailPage gives none): the settings' own column. */
export const watchRailIn = (box: HTMLElement | null) => watchRailWords(box?.querySelector<HTMLElement>('[data-cx-rail]') || null);
/** The rail's callback ref (no hook: the module stays plain for the benches that load it): its words fitted as it is drawn,
 * again when its size changes (the text size, the window, a line turned bold) and once the fonts are there; its watch ends
 * when it leaves the page. */
export function watchRailWords(el: HTMLElement | null) {
  for (const [rail, unwatch] of railsWatched) if (rail !== el && !rail.isConnected) { unwatch(); railsWatched.delete(rail); }
  if (!el || railsWatched.has(el)) return;
  fitRailWords(el);
  const win = el.ownerDocument?.defaultView as any, Observer = win?.ResizeObserver;
  const observer = typeof Observer === 'function' ? new Observer(() => { if (el.isConnected) fitRailWords(el); }) : null;
  observer?.observe(el);
  let live = true;
  el.ownerDocument?.fonts?.ready?.then(() => { if (live && el.isConnected) fitRailWords(el); }, () => undefined);
  railsWatched.set(el, () => { live = false; observer?.disconnect(); });
}
