/** Controller grid built as explicit rows.
 *
 * Steam's gamepad navigator does not move ←/→ reliably inside one wrapping Focusable
 * (`flow-children="grid"` or a wrapping row): on real hardware the D-pad can stay stuck
 * in the first column. A vertical Focusable holding one horizontal Focusable per row is
 * what Steam navigates well: ←/→ inside a row, ↑/↓ between rows, and each row asks Steam
 * to keep the column (MAINTAIN_X) when the focus enters it from above or below.
 * (Idea seen in DeckyHub, GPL-3.0; this is an independent implementation.)
 *
 * The number of columns follows the width actually available, like the previous CSS
 * `repeat(auto-fill, minmax(min, 1fr))`, and is only recomputed when the width changes.
 * When new items replace the focused one (page turn, shorter last page), the focus stays
 * on the same slot, or the last item.
 */
import { type CSSProperties, type ReactNode, type RefObject, useLayoutEffect, useRef, useState } from 'react';
import { Focusable } from '@decky/ui';
import { linearRowButton } from './controllerLinearNav';
import { focusedIn } from './core/focusReturn';
import { takeVerifiedSteamFocus } from './core/steamFocus';

/** NavEntryPositionPreferences.MAINTAIN_X (the enum is not needed at runtime). */
export const NAV_MAINTAIN_X = 2 as import('@decky/ui').NavEntryPositionPreferences;

/** Same count as CSS `repeat(auto-fill, minmax(min, 1fr))` with this gap. */
export function gridColumns(width: number, minItemWidth: number, gap: number, fallback: number): number {
  const w = Number(width), min = Math.max(1, Number(minItemWidth) || 1), g = Math.max(0, Number(gap) || 0);
  if (!Number.isFinite(w) || w <= 0) return Math.max(1, Math.floor(Number(fallback) || 1));
  return Math.max(1, Math.floor((w + g) / (min + g)));
}

export function chunkRows<T>(items: readonly T[], columns: number): T[][] {
  const n = Math.max(1, Math.floor(columns) || 1);
  const rows: T[][] = [];
  for (let i = 0; i < items.length; i += n) rows.push(items.slice(i, i + n));
  return rows;
}

function gridRows(container: Element): Element[] {
  const all = Array.from(container.children);
  const marked = all.filter((el) => el.hasAttribute('data-gd-grid-row'));
  // Rows are the container's only children; the marker is just a safety net.
  return marked.length ? marked : all;
}

/** Element of the `index`-th item of a ControllerGrid container (row-aware lookup). */
export function gridItemElement(container: Element | null | undefined, index: number): HTMLElement | null {
  if (!container || !(index >= 0)) return null;
  const rows = gridRows(container);
  const columns = rows[0]?.children.length || 0;
  if (!columns) return null;
  return (rows[Math.floor(index / columns)]?.children[index % columns] as HTMLElement | undefined) || null;
}

/** Index of the item that contains ``el`` in a ControllerGrid container, or -1. */
export function gridIndexOf(container: Element | null | undefined, el: Element | null | undefined): number {
  if (!container || !el || !container.contains(el)) return -1;
  const rows = gridRows(container);
  const columns = rows[0]?.children.length || 0;
  for (let r = 0; r < rows.length; r++) {
    const cells = rows[r].children;
    for (let c = 0; c < cells.length; c++) if (cells[c] === el || cells[c].contains(el)) return r * columns + c;
  }
  return -1;
}

type Props<T> = {
  items: readonly T[];
  renderItem: (item: T, index: number) => ReactNode;
  minItemWidth: number;
  gap?: number;
  /** The gap between two rows when it is not the one between two columns. */
  rowGap?: number;
  /** Optional action-row cap; catalogue pages retain their measured column count. */
  maxColumns?: number;
  /** The number of columns when the page knows it (storeLayout.columnsOf): nothing is measured. */
  columns?: number;
  /** Columns used until the container has been measured (non-DOM environments). */
  fallbackColumns?: number;
  gridRef?: RefObject<HTMLDivElement>;
  preferredFocus?: boolean;
  /** Preferred row as well as leaf, for a vertical Store sidebar. */
  preferredIndex?: number;
  style?: CSSProperties;
};

/** Whether the focus can be in the grid at all, read from the document alone: focusedIn then asks the browser whether it is
 * seen, which lays the whole page out — each of the Selection's shelves did, at each drawing of it (up to 35 ms of one task
 * on the console when a game's page is opened and closed at once), though one shelf at most holds the focus. */
const mayHoldFocus = (node: HTMLElement) => typeof node.querySelector !== 'function' || !!node.querySelector('.gpfocus') || node.contains(node.ownerDocument?.activeElement);

/** The columns a grid of the same kind measured last (its item width, gap and bounds): a grid drawn again — the
 * Selection's shelves back from a game's sheet — starts with them and does not read its width in the commit that draws it.
 * Each of the Selection's six shelves read its width there, a forced layout of the whole page per shelf: B from a sheet of
 * the Selection made a task of 58 to 83 ms (measured on the console), against 33 ms from « Tous les jeux » (one grid). */
const knownColumns = new Map<string, number>();
export const gridColumnsKnown = (key: string) => knownColumns.get(key);

export function ControllerGrid<T>({ items, renderItem, minItemWidth, gap = 10, rowGap = gap, columns: given, fallbackColumns = 2, maxColumns = Infinity, gridRef, preferredFocus, preferredIndex = -1, style }: Props<T>) {
  const own = useRef<HTMLDivElement>(null);
  const ref = gridRef || own;
  const kind = `${minItemWidth}|${gap}|${maxColumns}|${fallbackColumns}`;
  const [measured, setColumns] = useState(() => knownColumns.get(kind) ?? Math.max(1, Math.min(maxColumns, fallbackColumns)));
  const columns = given || measured;
  useLayoutEffect(() => {
    const node = ref.current;
    if (!node || given) return;
    // `box`: the width the browser has just laid out, given with the observer's answer. Reading it from the node there forced
    // a second layout of the page (22 ms of one LB / RB frame, measured on the console)
    const measure = (box?: DOMRectReadOnly) => {
      const width = box && box.width > 0 ? Math.round(box.width + 2 * box.left) : node.clientWidth;
      const next = Math.max(1, Math.min(maxColumns, gridColumns(width, minItemWidth, gap, fallbackColumns)));
      if (knownColumns.size > 32 && !knownColumns.has(kind)) knownColumns.clear();
      knownColumns.set(kind, next);
      setColumns((cur) => (cur === next ? cur : next));
    };
    // Read now only for a kind of grid never measured (else its first frame would have the fallback's columns); a kind
    // already known is measured by the ResizeObserver's first answer, after the browser's own layout, never forcing one
    const observed = typeof ResizeObserver !== 'undefined';
    if (!observed || !knownColumns.has(kind)) measure();
    if (observed) {
      const observer = new ResizeObserver((entries) => measure(entries?.[entries.length - 1]?.contentRect));
      observer.observe(node);
      return () => observer.disconnect();
    }
    const resized = () => measure();
    window.addEventListener('resize', resized);
    return () => window.removeEventListener('resize', resized);
  }, [kind, given]);
  // Which item holds the controller focus in the DOM about to be replaced (render-time
  // read). A page turn or a shorter page can remove that item: the effect below then hands
  // the focus to the same slot, or to the last item, instead of letting it fall off.
  const focusedBefore = useRef(-1);
  const node = ref.current;
  if (node) {
    const now = mayHoldFocus(node) ? focusedIn(node.ownerDocument) : null;
    focusedBefore.current = now ? gridIndexOf(node, now) : -1;
  }
  useLayoutEffect(() => {
    const index = focusedBefore.current;
    const container = ref.current;
    if (index < 0 || !container || !items.length) return;
    const now = focusedIn(container.ownerDocument);
    if (now && container.contains(now)) return;
    const target = gridItemElement(container, Math.min(index, items.length - 1));
    if (!target) return;
    const view = container.ownerDocument.defaultView;
    const later = (f: () => void) => (view?.requestAnimationFrame ? view.requestAnimationFrame(f) : setTimeout(f, 16));
    later(() => { if (target.isConnected) takeVerifiedSteamFocus(target); });
  });
  const rows = chunkRows(items, columns);
  const preferredRow=preferredIndex>=0 && preferredIndex<items.length?Math.floor(preferredIndex/columns):-1;
  return <Focusable ref={ref} data-gd-grid="1" data-gd-grid-columns={columns} flow-children="column" preferredFocus={preferredFocus || preferredRow>=0 || undefined}
    style={{ display: 'flex', flexDirection: 'column', gap: rowGap, ...style }}>
    {rows.map((row, r) => <Focusable key={`row-${r}`} data-gd-grid-row="1" preferredFocus={r===preferredRow || undefined} flow-children="row" navEntryPreferPosition={NAV_MAINTAIN_X}
      onButtonDown={linearRowButton}
      style={{ display: 'grid', gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))`, gap }}>
      {row.map((item, c) => renderItem(item, r * columns + c))}
    </Focusable>)}
  </Focusable>;
}
