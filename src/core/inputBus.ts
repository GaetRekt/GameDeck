/**
 * The one place where GameDeck takes an event away from Steam, and the one register of its capture listeners.
 *
 * Fourteen files each stopped events on their own and twenty-six registered capture listeners on Steam's documents:
 * one forgotten guard was enough to take a button away from another plugin on a game's page, and nothing said which
 * file had done it. Every stop now goes through `take`, which counts it per owner and notes the ones that neither
 * come from a GameDeck element, nor happen on a GameDeck route, nor carry the focus into a GameDeck element; every
 * capture listener goes through `onCapture`, so that all of them are released together when the plugin is unloaded.
 *
 * Each registration keeps its own listener on purpose. One listener dispatching to all of them would run GameDeck's
 * handlers together at the place of the first one registered: a listener another plugin registered in between would
 * then come after an event GameDeck takes, where today it comes before.
 *
 * `take` does not refuse: when it is called the focus has already been moved, and letting Steam handle the same
 * press too would move it a second time. It counts, and the diagnostic shows what was taken from elsewhere.
 *
 * No dependency on purpose: this module is loaded by every navigation bench.
 */
const taken: Record<string, number> = {}, outside: Record<string, number> = {};
const listening = new Map<() => void, [owner: string, events: number]>();
let lastOutside: { owner: string; type: string; at: number } | null = null;

/** The mark of an element GameDeck put around a page of Steam: what it holds is Steam's own (the Downloads page). */
export const STEAM_CONTENT = 'data-gd-steam-content';

/** Whether an element is one GameDeck put in the page, or sits inside one. */
export function inGameDeck(target: any): boolean {
  try {
    for (let el = target, depth = 0; el && depth < 40; el = el.parentElement, depth++) {
      const id = String(el.id || ''), cls = typeof el.className === 'string' ? el.className : '';
      let ours = id.startsWith('gamedeck') || /(^|\s)(gd-|gamedeck-)/.test(cls);
      const attributes = el.attributes;
      for (let i = 0; attributes && i < attributes.length; i++) {
        const name = String(attributes[i]?.name || '');
        if (name === STEAM_CONTENT) return false;
        if (name.startsWith('data-gd-') || name.startsWith('data-gamedeck-')) ours = true;
      }
      if (ours) return true;
    }
  } catch {}
  return false;
}

/**
 * Whether the page is one of GameDeck's own routes (its library, its Store). Steam's route is the address of the
 * context the plugin runs in; the window that draws it keeps one address for every page.
 */
export function onGameDeckRoute(doc: any): boolean {
  try { if (/\/gamedeck/i.test(String((globalThis as any).window?.location?.pathname || ''))) return true; } catch {}
  try { return /\/gamedeck/i.test(String(doc?.defaultView?.location?.pathname || '')); } catch { return false; }
}

/**
 * Takes the event: Steam and the listeners after this one no longer see it. `owner` is the file that decided so,
 * `into` the element the focus was given to when the event came from one of Steam's own.
 * `immediate` false leaves the other listeners of the same element their turn.
 */
export function take(event: any, owner: string, into?: any, immediate = true): void {
  const real = event?.native || event;
  try { real?.preventDefault?.(); real?.stopPropagation?.(); if (immediate) real?.stopImmediatePropagation?.(); } catch {}
  taken[owner] = (taken[owner] || 0) + 1;
  const target = event?.target || real?.target;
  if (inGameDeck(target) || inGameDeck(into) || onGameDeckRoute(target?.ownerDocument)) return;
  outside[owner] = (outside[owner] || 0) + 1;
  lastOutside = { owner, type: String(real?.type || '').slice(0, 24), at: Date.now() };
}

/** A capture listener on one of Steam's documents or elements; the function returned removes it. */
export function onCapture(target: any, type: string | string[], handler: (event: any) => void, owner: string, options?: { once?: boolean; passive?: boolean }): () => void {
  if (!target?.addEventListener) return () => {};
  const types = Array.isArray(type) ? type : [type];
  for (const name of types) target.addEventListener(name, handler, options ? { capture: true, ...options } : true);
  const off = () => {
    if (!listening.delete(off)) return;
    for (const name of types) try { target.removeEventListener(name, handler, true); } catch {}
  };
  listening.set(off, [owner, types.length]);
  return off;
}

/** Releases every capture listener at once — when the plugin is unloaded. */
export function releaseAllCapture(): number {
  const all = [...listening.keys()];
  for (const off of all) off();
  return all.length;
}

/** For the diagnostic: who took how many events, how many from outside GameDeck, who listens. */
export function inputBusStatus() {
  const owners: Record<string, number> = {};
  let events = 0;
  for (const [owner, count] of listening.values()) { owners[owner] = (owners[owner] || 0) + 1; events += count; }
  return { taken: { ...taken }, taken_outside_gamedeck: { ...outside }, last_outside: lastOutside, listening: owners, listening_total: listening.size, listening_events: events };
}
