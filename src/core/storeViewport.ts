/** Restore the exact browsing position after a game detail or a Store route remount.
 * Memory-only, bounded by view and filter signature. No HTTP, localStorage or timers. */
type Position = { scroll: number; focusedId: string; slot: number; writtenAt: number };
const entries = new Map<string, Position>();
// The scrolling parent of each grid, found once: walking up at each step of the cross read the sizes of every parent
// right after the focus moved, a layout forced at each press.
const found = new WeakMap<HTMLElement, HTMLElement>();
function scroller(grid: HTMLElement | null): HTMLElement | null {
  if (!grid) return null;
  const kept = found.get(grid);
  if (kept && kept.isConnected && kept.contains(grid)) return kept;
  for (let el = grid.parentElement; el; el = el.parentElement) {
    if (el.scrollHeight > el.clientHeight + 24 && el.clientHeight > 0) { found.set(grid, el); return el; }
  }
  return (grid.ownerDocument.scrollingElement as HTMLElement | null) || null;
}
export function rememberStoreViewport(kind: string, key: string, grid: HTMLElement | null, focusedId = '', slot = 0): void {
  const node = scroller(grid);
  if (!node || !key) return;
  const identity = `${kind}:${key}`;
  entries.delete(identity);
  entries.set(identity, {scroll: Math.max(0, node.scrollTop), focusedId, slot: Math.max(0,slot), writtenAt: Date.now()});
  while (entries.size > 8) entries.delete(entries.keys().next().value as string);
}
export function restoreStoreViewport(kind: string, key: string, grid: HTMLElement | null): Position | null {
  // nothing kept for this grid (the Selection's other shelves): no walk up its parents, whose reads force a layout
  const position = entries.get(`${kind}:${key}`);
  if (!position || Date.now() - position.writtenAt > 30 * 60_000) return null;
  const node = scroller(grid);
  if (!node) return null;
  node.scrollTop = Math.min(position.scroll, Math.max(0, node.scrollHeight - node.clientHeight));
  return {...position};
}
export function storeViewportCount() { return entries.size; }
