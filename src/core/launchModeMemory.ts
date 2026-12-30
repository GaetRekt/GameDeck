/**
 * The mode dialog opens on the mode chosen last for that game.
 *
 * Someone who plays the
 * multiplayer of a game through its launcher pressed « right » then A at every launch. The last mode that really
 * started is kept per game, on this console only (the interface's own storage: sixty-four games at most, the oldest
 * forgotten first). A mode the game no longer offers, or storage that cannot be read, gives the first mode as before.
 */
const KEY = 'gamedeck.launch-mode.v1', MAX_GAMES = 64, MAX_ID = 96;
type Store = { getItem: (key: string) => string | null; setItem: (key: string, value: string) => void };

function storage(given?: Store | null): Store | null {
  if (given !== undefined) return given;
  try { return window.localStorage; } catch { return null; }
}

function read(store: Store | null): Record<string, string> {
  try {
    const kept = JSON.parse(store?.getItem(KEY) || '{}');
    return kept && typeof kept === 'object' && !Array.isArray(kept) ? kept : {};
  } catch { return {}; }
}

const usable = (id: unknown): id is string => typeof id === 'string' && id.length > 0 && id.length <= MAX_ID;

/** The place, in the modes offered now, of the mode chosen last for this game; 0 when there is none. */
export function preferredMode(gameId: string, modes: { id: string }[], store?: Store | null): number {
  if (!usable(gameId) || !Array.isArray(modes)) return 0;
  const last = read(storage(store))[gameId];   // (what an object inherits is never a string: `usable` leaves it out)
  const place = usable(last) ? modes.findIndex((mode) => mode?.id === last) : -1;
  return place < 0 ? 0 : place;
}

/** Called once a mode really started. Never throws: a console that refuses the storage plays as before. */
export function rememberMode(gameId: string, modeId: string, store?: Store | null): void {
  if (!usable(gameId) || !usable(modeId)) return;
  try {
    const target = storage(store), kept = read(target);
    if (!target) return;
    delete kept[gameId];                                   // moved to the end: the most recent
    kept[gameId] = modeId;
    const names = Object.keys(kept).filter((name) => usable(name) && usable(kept[name]));
    target.setItem(KEY, JSON.stringify(Object.fromEntries(names.slice(-MAX_GAMES).map((name) => [name, kept[name]]))));
  } catch {}
}
