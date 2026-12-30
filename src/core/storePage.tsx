/** The measures of the Catalogue's pages, read once from the window Steam draws them in and shared by the scene, the tiles, the
 * list and a game's sheet: src/shared/storeLayout.ts gives the edges (the same file as Découvrir's), this module what they
 * depend on — the window, the height of Steam's bar and of its legend, « Taille du texte ». No component writes one by hand. */
import { createContext, useContext, useLayoutEffect, useRef, useState, type ReactNode, type RefObject } from 'react';
import { LEGEND, SHELF, TILE, TOP, listPage, sheetPage, shelfPage } from '../shared/storeLayout';
import { holdPen } from './tileWords';

/** `top`: where the page starts (under Steam's bar, and under the line that says a game has just been installed); `bar`: the bar's own height;
 *  `font`: the family the page is written in ('' while no page was measured). */
export type StoreWindow = { width: number; height: number; scale: number; legend: number; top: number; bar: number; font?: string };
const pagesOf = (w: StoreWindow) => ({ window: w, shelf: shelfPage(w.width, w.height, w.scale, w.legend, w.top), list: listPage(w.width, w.height, w.scale, w.legend),
  sheet: sheetPage(w.width, w.height, w.scale, w.legend, w.bar) });
export type StorePages = ReturnType<typeof pagesOf>;

/** The last window measured: a rubric, a sheet drawn after the first one start with it, without reading anything. */
let last: StoreWindow = { width: 1500, height: 845, scale: 1, legend: LEGEND, top: TOP, bar: TOP };
const Pages = createContext<StorePages | null>(null);
/** The page's measures. Outside the Catalogue's frame (a panel, a bench) the last window known. */
export function useStorePages(): StorePages { const given = useContext(Pages); return given || pagesOf(last); }

const same = (a: StoreWindow, b: StoreWindow) => a.width === b.width && a.height === b.height && a.scale === b.scale && a.legend === b.legend && a.top === b.top && a.bar === b.bar && a.font === b.font;
/** Where an element stands in the window by the layout alone. Steam slides a page up and grows it as it opens it (translate, scale):
 * read on the screen at that moment, the page started at 60 px instead of 40, and what the scene lost or took stayed. */
const placed = (el?: HTMLElement | null) => { let top = 0, e = el; if (!e) return undefined; for (; e; e = e.offsetParent as HTMLElement | null) top += e.offsetTop; return top; };
/** What the probe reads: its first child is as tall as Steam's legend and as wide as 100 px of text at this size, its second as
 * tall as Steam's bar. A height that is not one (no theme, no Steam) leaves the usual one. */
export function readStoreWindow(probe: HTMLElement | null, page?: HTMLElement | null): StoreWindow {
  const view = probe?.ownerDocument?.defaultView, legend = probe?.children[0] as HTMLElement | undefined, bar = probe?.children[1] as HTMLElement | undefined;
  const within = (n: number | undefined, from: number, to: number, usual: number) => (n !== undefined && n >= from && n <= to ? Math.round(n) : usual);
  const under = within(bar?.offsetHeight, 0, 120, TOP);
  const font = (probe && view?.getComputedStyle?.(probe)?.fontFamily) || last.font || '';
  holdPen(probe, font);
  return { font, width: view?.innerWidth || last.width, height: view?.innerHeight || last.height, legend: within(legend?.offsetHeight, 24, 120, LEGEND), bar: under,
    top: within(placed(page), under, under + 240, under),
    scale: legend && legend.offsetWidth >= 100 && legend.offsetWidth <= 200 ? legend.offsetWidth / 100 : 1 };
}

/** Gives the measures to the pages in it, and reads them again when the window, the legend, the bar or the text's size change
 * (a ResizeObserver on the probe: nothing is polled). */
export function StorePagesProvider({ page, view: rubric, children }: { page?: RefObject<HTMLElement>; view?: string; children: ReactNode }) {
  const probe = useRef<HTMLDivElement>(null), [now, setNow] = useState<StoreWindow>(last);
  useLayoutEffect(() => {
    const el = probe.current, view = el?.ownerDocument?.defaultView;
    const read = () => { const next = readStoreWindow(probe.current, page?.current); if (!same(last, next)) last = next; setNow((held) => (same(held, next) ? held : next)); };
    read();
    view?.addEventListener('resize', read);
    const Observer = (view as any)?.ResizeObserver, observer = Observer && el ? new Observer(read) : null;
    if (el) for (const child of Array.from(el.children)) observer?.observe(child);
    if (page?.current) observer?.observe(page.current);
    return () => { view?.removeEventListener('resize', read); observer?.disconnect(); };
  }, [rubric]);
  const pages = useRef<StorePages | null>(null);
  if (!pages.current || !same(pages.current.window, now)) pages.current = pagesOf(now);
  return <Pages.Provider value={pages.current}>
    <div ref={probe} aria-hidden="true" style={{ position: 'absolute', visibility: 'hidden', pointerEvents: 'none', width: 0, height: 0, overflow: 'hidden' }}>
      <div style={{ position: 'absolute', height: `var(--gamepadui-current-footer-height, ${LEGEND}px)`, width: 'calc(100px * var(--cx-text-scale, 1))' }} />
      <div style={{ position: 'absolute', height: `calc(var(--gd-steam-header-height, ${TOP}px) + env(safe-area-inset-top, 0px))`, width: 1 }} />
    </div>
    {children}
  </Pages.Provider>;
}

/** Where a tile of a shelf stands once the browser brought it « nearest » into view: its shelf exactly under the scene, the next
 * shelf's title above the legend — the same place whether the player comes from above or from below. */
export function shelfMargins(p: StorePages) {
  const { shelf } = p;
  return { scrollMarginTop: shelf.covers - p.window.top, scrollMarginBottom: shelf.limit - shelf.foot };
}

/** The focus went to `node`: its shelf (or its part of the page) is put under the scene, which keeps the page's top; a control
 * further down a part taller than the page is then brought above its foot. Returns how far the page moved. */
export function placeUnderScene(page: HTMLElement | null, node: HTMLElement | null): number {
  if (!page || !node || !page.contains(node)) return 0;
  const box = page.getBoundingClientRect(), scene = page.querySelector<HTMLElement>('[data-gd-store-scene]');
  const top = scene && !scene.hasAttribute('data-gd-scene-away') ? scene.getBoundingClientRect().bottom : box.top, r = node.getBoundingClientRect(), room = TILE.gap;
  const tile = node.closest<HTMLElement>('[data-gd-store-tile], [data-gd-store-shelf-more]');
  if (tile) {
    const t = tile.getBoundingClientRect(), above = parseFloat(page.ownerDocument.defaultView?.getComputedStyle(tile).scrollMarginTop || '') || 0;
    return above ? moved(page, t.top - box.top - above) : r.bottom > box.bottom - room ? moved(page, r.bottom - box.bottom + room) : r.top < top + room ? moved(page, r.top - top - room) : 0;
  }
  // the page then starts on a title: the highest part before the control that leaves it in view stands under the scene; else the control itself
  let part = node.closest<HTMLElement>('[data-gd-store-shelf]'), start: number | null = null;
  for (; part; part = part.previousElementSibling as HTMLElement | null) {
    const from = part.getBoundingClientRect().top;
    if (r.bottom - from + SHELF.above + room > box.bottom - top) break;
    start = from;
  }
  if (start !== null) return moved(page, start - top - SHELF.above);
  return r.bottom > box.bottom - room ? moved(page, r.bottom - box.bottom + room) : r.top < top + room ? moved(page, r.top - top - room) : 0;
}
function moved(page: HTMLElement, by: number): number {
  if (Math.abs(by) < 1) return 0;
  const from = page.scrollTop;
  page.scrollTop = Math.max(0, Math.min(page.scrollHeight - page.clientHeight, from + by));
  return page.scrollTop - from;
}
