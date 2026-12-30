/**
 * A game whose multiplayer fix opens its own web site over the game, the first time it starts.
 *
 * Seen with Pico Park and Duck Game: about a minute after the first launch the fix asks for its
 * site; Steam shows it in its web browser, in front of the game, with the advertising the site carries. The game is
 * running behind — Duck Game was on its title screen — but B does not bring it back: the player is left on a foreign
 * page. Asking Steam's own router to go back does.
 *
 * Only for a game the backend knows as launched through such a fix, only while it runs, only during its first three
 * minutes, and once: after that the browser is the player's. Nothing is read from the page and nothing is blocked.
 */
const WINDOW_MS = 180000;

type History = { location?: { pathname?: string }; listen?: (cb: (location: any) => void) => (() => void) | void; goBack?: () => void; back?: () => void };

export function steamHistory(): History | null {
  try { return (globalThis as any).SteamUIStore?.WindowStore?.GamepadUIMainWindowInstance?.m_history || null; } catch { return null; }
}

/** Watches one launch; returns what stops the watch. `said` is told once, when the page was left. */
export function watchFixPage(history: History | null, said: () => void, stillRunning: () => boolean,
  timers: { set: (cb: () => void, ms: number) => any; clear: (id: any) => void } = { set: (cb, ms) => setTimeout(cb, ms), clear: (id) => clearTimeout(id) }): () => void {
  if (!history || typeof history.listen !== 'function') return () => {};
  let done = false, unlisten: any = null, timer: any = null;
  const stop = () => { if (done) return; done = true; try { if (typeof unlisten === 'function') unlisten(); } catch {} if (timer !== null) timers.clear(timer); };
  const leave = (location: any) => {
    if (done || String(location?.pathname || '') !== '/externalweb') return;
    if (!stillRunning()) { stop(); return; }
    stop();
    try { if (typeof history.goBack === 'function') history.goBack(); else if (typeof history.back === 'function') history.back(); else return; } catch { return; }
    said();
  };
  try { unlisten = history.listen(leave); } catch { return () => {}; }
  timer = timers.set(stop, WINDOW_MS);
  leave(history.location);   // already there when the answer came
  return stop;
}
