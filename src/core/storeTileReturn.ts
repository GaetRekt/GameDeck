/**
 * Back from a game's sheet in the Store: the tile that was opened takes the focus again.
 *
 * The request used to be dropped as soon as it was scheduled. When the catalogue had changed during the visit — which
 * opening the sheet of a game not yet documented does by itself — the page was read again on return, its rows arrived
 * before the focus was given, the pending focus was cancelled with the old rows, and nothing asked again: the focus
 * stayed where Steam had put it, on the first entry of the side menu.
 *
 * The request now lasts until the focus is given. No dependency: the bench loads this file as it is.
 */
export type TileIntent = { current: boolean };

/** The tile to come back to: the game that was opened, else the place it had, else the first tile. -1: no tile. */
export function tileToReturnTo(rows: { id?: string }[], wanted: { id: string; slot: number }): number {
  if (!rows.length) return -1;
  const found = wanted.id ? rows.findIndex((game) => game?.id === wanted.id) : -1;
  return found >= 0 ? found : Math.min(Math.max(0, Math.floor(Number(wanted.slot) || 0)), rows.length - 1);
}

/**
 * To call from an effect that depends on the rows; what it returns is the effect's cleanup.
 * `intent` stays set until `focusAt` has been called, so rows that change in between ask again.
 */
export function scheduleTileReturn(intent: TileIntent, rows: { id?: string }[], wanted: { id: string; slot: number },
  focusAt: (slot: number) => unknown, delay = 60): (() => void) | undefined {
  if (!intent.current || !rows.length) return undefined;
  const slot = tileToReturnTo(rows, wanted);
  const timer = setTimeout(() => { intent.current = false; try { focusAt(slot); } catch {} }, delay);
  return () => clearTimeout(timer);
}
