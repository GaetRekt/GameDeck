/** Back on the game's page after « Quitter ». A game started from its page in the Catalogue runs through its Steam
 * shortcut; when it stops, Steam shows the shortcut's own page. The player came from the Catalogue's page of the game:
 * that is where they go back to. Steam's word that the game stopped (onAppLifetime) brings the Catalogue back, and the
 * rubric that was open finds the game's page again (takePlayReturn).
 * A start that never comes within START_WAIT_MS is forgotten; only one game at a time is followed. Nothing here touches
 * Steam itself: the caller hands in the lifetime feed and the navigation, so that a bench drives it as it is. */
export const START_WAIT_MS = 90_000;
/** Steam draws its own page of the game once it has stopped; the Catalogue comes after it. */
export const RETURN_DELAY_MS = 700;

type Lifetime = (cb: (appId: number, running: boolean) => void) => () => void;
export type PlayReturnDeps = { lifetime: Lifetime; navigate: () => void; now?: () => number; later?: (f: () => void, ms: number) => unknown };
type Pending = { appId: number; view: string; card: any; started: boolean; at: number };

let pending: Pending | null = null;
let ready: { view: string; card: any } | null = null;
let off: (() => void) | null = null;

function stop() { try { off?.(); } catch {} off = null; }

/** « Jouer » on a game's page of the rubric `view` started `appId`: come back to `card` once it stops. */
export function returnHereAfterPlay(appId: number, view: string, card: any, deps: PlayReturnDeps): void {
  const id = Number(appId) >>> 0;
  if (!id || !card?.id) return;
  const now = deps.now || Date.now, later = deps.later || ((f: () => void, ms: number) => setTimeout(f, ms));
  stop(); ready = null;
  pending = { appId: id, view, card, started: false, at: now() };
  off = deps.lifetime((app, running) => {
    const p = pending;
    if (!p || (Number(app) >>> 0) !== p.appId) return;
    if (running) { p.started = true; return; }
    pending = null; stop();
    if (!p.started) return;
    ready = { view: p.view, card: p.card };
    later(() => { if (ready) deps.navigate(); }, RETURN_DELAY_MS);
  });
  later(() => { if (pending && pending.appId === id && !pending.started && now() - pending.at >= START_WAIT_MS) { pending = null; stop(); } }, START_WAIT_MS);
}

/** The rubric `view` drawn again: the game's page it should open, once, or null. */
export function takePlayReturn(view: string): any | null {
  if (!ready || ready.view !== view) return null;
  const card = ready.card; ready = null; return card;
}

/** Another place was chosen meanwhile (an entry into the Catalogue from elsewhere): nothing to come back to. */
export function forgetPlayReturn(): void { pending = null; ready = null; stop(); }
