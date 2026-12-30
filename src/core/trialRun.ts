/** A trial run never makes a toast — neither on the screen nor in Steam's tray (four entries
 * « Scope Trial » / « VerifScope » stayed there, among the user's own notifications).
 *
 * Two marks, read where a toast is given (controllerFiles.notify, the achievements' toast, the background notifier):
 * - `globalThis.GameDeckTrial`, set by a test harness before it tries anything on the console and kept until it is done (the same
 *   rule as MediaDeck's `MediaDeckTrial`): every toast of GameDeck is silenced meanwhile — nothing reaches Steam, not even its
 *   tray; the event stays in GameDeck's own history;
 * - a transfer whose line says `trial: true` (an installation started with `{ trial: true }`, gamedeck/core/local_payload.py):
 *   its end is never announced, and it never touches Steam's library.
 * No import: a bench hands this module over as it is. */
export const trialStatus = { silenced: 0 };

/** True (and counted) when a toast must stay silent: `GameDeckTrial` is set on the console, or the line given is a trial. */
export function silencedByTrial(x?: any, scope: any = globalThis): boolean {
  let on = false;
  try { on = !!scope?.GameDeckTrial || x?.trial === true; } catch { /* nothing to read */ }
  if (on) trialStatus.silenced += 1;
  return on;
}
