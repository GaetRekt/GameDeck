/**
 * When the watcher of Steam's Downloads page may skip its full look at the page.
 *
 * The full look costs about 8 ms on a console. The address of the page tells cheaply that Steam is not on
 * Downloads — once it is known that the address follows the page, which is learned at the first change of address
 * (`learning` → `on`). Until then every pass looked at the whole page: once a second, for as long as Steam stayed
 * on the page it was on when the plugin loaded — a console left on its home screen (workers registry: 27 full looks in 25 s).
 *
 * Still learning, after half a minute on the same address, one full look every five seconds is enough: if the
 * address did not follow the page, that look finds Downloads, turns the gate `off`, and every pass looks again.
 * No dependency: the bench loads this file as it is.
 */
export type RouteGate = 'off' | 'learning' | 'on';
export type GateState = { routeGate: RouteGate; firstHref: string; lastFullScan: number; lastPositive: number; mountedAt: number };

export const GATE_FULL_LOOK_MS = 5000, GATE_LEARNING_QUIET_MS = 30000, GATE_TRANSITION_GRACE_MS = 2200;

/** True when this pass may skip the full look. Updates `state.firstHref` and turns `learning` into `on`. */
export function downloadsGateAllowsSkip(state: GateState, href: string, now: number): boolean {
  if (state.routeGate === 'off') return false;
  if (!state.firstHref) state.firstHref = href;
  else if (href !== state.firstHref && state.routeGate === 'learning') state.routeGate = 'on';
  if (!href.includes('/routes/') || href.includes('download')) return false;
  if (state.lastPositive && now - state.lastPositive < GATE_TRANSITION_GRACE_MS) return false;
  if (state.routeGate !== 'on' && now - state.mountedAt < GATE_LEARNING_QUIET_MS) return false;
  return now - state.lastFullScan < GATE_FULL_LOOK_MS;
}
