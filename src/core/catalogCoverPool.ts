/** Browser-lazy cover loading with a bounded shared pool (DeckyHub-style).
 * HTTP fetch is still performed by <img> and its normal browser cache; the pool
 * merely limits simultaneous card images and does not prefetch offscreen artwork.
 */
const LIMIT = 8;
let active = 0;
const waiting: Array<{ start: (release: () => void) => void; cancelled: boolean }> = [];
function pump(): void {
  while (active < LIMIT && waiting.length) {
    const next = waiting.shift()!;
    if (next.cancelled) continue;
    active++;
    let released = false;
    next.start(() => {
      if (released) return;
      released = true;
      active = Math.max(0, active - 1);
      pump();
    });
  }
}
/** Returns a cancellation function. Call release after img load/error/unmount. */
export function queueCover(start: (release: () => void) => void): () => void {
  const entry = { start, cancelled: false };
  waiting.push(entry);
  pump();
  return () => { entry.cancelled = true; };
}
