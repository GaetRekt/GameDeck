/** What B does in the install window: one notch back, never the whole window at once (charter § 4).
 * - at the second step, an open fold (« Autres versions et méthodes », « Détails techniques ») folds first — the focus
 *   goes to its title; a fold held open while the window waits for a choice in it is not one B can fold;
 * - at the first step, open filters close;
 * - the second step goes back to the list of versions once the player has seen it; a window opened on the advised
 *   release was not reached through the list (46 versions would come up at B), so there B closes it;
 * - only then does B close the window.
 * Pure: no React, no Steam, so that a bench drives it as it is. */
export type InstallBackState = {
  sourceStep: boolean;
  multiSource: boolean;
  showFilters: boolean;
  openFolds: Record<string, boolean>;
  /** « Autres versions et méthodes » held open by the window (a method to choose, a phone step). */
  forcedFold: boolean;
  /** The list of versions was shown in this window. */
  listSeen: boolean;
};
export type InstallBackNotch = { kind: 'fold'; fold: string } | { kind: 'filters' } | { kind: 'versions' } | { kind: 'close' };

export function installBack(state: InstallBackState): InstallBackNotch {
  if (!state.sourceStep) {
    const fold = ['technical', 'choices'].find((id) => !!state.openFolds?.[id] && !(id === 'choices' && state.forcedFold));
    if (fold) return { kind: 'fold', fold };
    if (state.multiSource && state.listSeen) return { kind: 'versions' };
    return { kind: 'close' };
  }
  if (state.showFilters) return { kind: 'filters' };
  return { kind: 'close' };
}
