import { useEffect, type RefObject } from 'react';

const locks = new WeakMap<HTMLElement, {count:number; wasInert:boolean}>();
/** Only disable GameDeck's own background while Steam owns modal focus.
 * Reference counts preserve nested dialogs and the previous accessibility state. */
export function shieldStoreBackground(panel: HTMLElement | null) {
  const roots = Array.from(panel?.ownerDocument.querySelectorAll<HTMLElement>('[data-gd-store-shell]') || [])
    .filter(root => !root.contains(panel));
  for (const root of roots) {
    const state = locks.get(root) || {count:0,wasInert:root.inert};
    state.count++; locks.set(root,state); root.inert = true;
  }
  let released = false;
  return () => {
    if (released) return; released = true;
    for (const root of roots) {
      const state = locks.get(root);
      if (state && --state.count === 0) { root.inert = state.wasInert; locks.delete(root); }
    }
  };
}
export function useInstallBackgroundShield(ref: RefObject<HTMLElement>) {
  useEffect(() => shieldStoreBackground(ref.current), []);
}
