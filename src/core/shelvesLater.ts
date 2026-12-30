/** The return to the Selection (B from a sheet opened from it): the page draws again and gives the focus back in one task, so
 * the shelves further down are drawn after the first frame — and a few at a time, one small task per frame, never all of
 * them in one task (eleven shelves made a task of 50 to 71 ms right after the first frame). */

/** Shelves drawn at each frame after the return. */
export const SHELVES_AT_ONCE = 2;
/** How many lower shelves (after the first two) the page shows: -1 all of them, ARRIVAL none yet nor anything under the first. */
export type LowerShown = number;
/** The rubric just opened (LB / RB, the rail): its first frame has the carousel and the first shelf — what is on screen —,
 * the next one the rest of the top, then the shelves further down a few at a time. */
export const ARRIVAL: LowerShown = -2;
/** The page's first shelves to draw now. */
export function upperShelves<T>(home: readonly T[], shown: LowerShown): T[] { return home.slice(0, shown === ARRIVAL ? 1 : 2); }

/** Where the sheet was opened from: the hero, the local shelf, a shelf of the home (`home:N`), the browse grid. */
export type OpenedFrom = { shelf: string; slot: number; id: string } | null;

/** The lower shelves shown at the return: none (drawn after the first frame) when the tile to give the focus back to is on
 * the hero, the local shelf or one of the two first shelves of the home; all of them otherwise (the tile may be below). */
export function lowerAtReturn(from: OpenedFrom, mode: string): LowerShown {
  if (!from || mode !== 'home') return -1;
  const s = from.shelf;
  return s === 'hero' || s === 'local' || (s.startsWith('home:') && Number(s.slice(5)) < 2) ? 0 : -1;
}
/** The lower shelves shown at the next frame: SHELVES_AT_ONCE more, -1 once all of them are. */
export function lowerNext(shown: LowerShown, total: number, step = SHELVES_AT_ONCE): LowerShown {
  if (shown === ARRIVAL) return 0;
  if (shown < 0) return -1;
  const next = shown + Math.max(1, step);
  return next >= total ? -1 : next;
}
/** The lower shelves to draw now (the home's shelves after the first two). */
export function lowerShelves<T>(home: readonly T[], shown: LowerShown): T[] {
  const lower = home.slice(2);
  return shown === ARRIVAL ? [] : shown < 0 ? lower : lower.slice(0, shown);
}
