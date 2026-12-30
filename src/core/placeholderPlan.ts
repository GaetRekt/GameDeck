/** What the Catalogue hides of its shortcuts in Steam's hidden collection and shows again (see
 * src/steamPlaceholderHide.ts). Pure: no import, a test runs it as it is. */
const MOST = 2000;
const shortcutId = (n: unknown) => { const id = Number(n) >>> 0; return id >= 0x80000000 ? id : 0; };

export type Plan = { hide: number[]; show: number[]; mine: number[] };

/** What to hide and to show again: `waiting` the shortcuts of games to install, `installed` those of installed games, `mine`
 * what the Catalogue hid before, `hidden` what Steam hides now, `gone` the shortcuts known to be gone (Steam's list read and
 * without them, and no row of the Catalogue waiting on them).
 * A shortcut the Catalogue hid is kept in `mine` until it is installed (shown again) or known gone. A
 * pass that did not see it (Steam's list of apps read before that shortcut, the catalogue read in part) used to forget it: it
 * then stayed in « Cachés » after its game was installed, the Catalogue no longer knowing it had put it there. */
export function placeholderPlan(waiting: readonly number[], installed: readonly number[], mine: readonly number[], hidden: readonly number[], gone: readonly number[] = []): Plan {
  const own = new Set(mine.map(shortcutId).filter(Boolean)), now = new Set(hidden.map((n) => Number(n) >>> 0));
  const waits = new Set(waiting.map(shortcutId).filter(Boolean)), done = new Set(installed.map(shortcutId).filter(Boolean));
  const lost = new Set(gone.map(shortcutId).filter(Boolean));
  const hide = [...waits].filter((id) => !done.has(id) && !own.has(id) && !now.has(id));
  const show = [...own].filter((id) => done.has(id) && now.has(id));
  // installed (shown again, or shown by the player meanwhile) or known gone: forgotten; anything else, kept
  const keep = [...own].filter((id) => !done.has(id) && (waits.has(id) || !lost.has(id)));
  return { hide, show, mine: [...keep, ...hide].slice(-MOST) };
}

