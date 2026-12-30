import { useRef } from 'react';
import { firstControl, useFocusHandoff } from './focusHandoff';
import { focusedIn } from './focusReturn';

/** Explicit user-driven handoffs only; late data never takes focus back. */
export function useManagedLibraryFocus() {
  const managedRootRef = useRef<HTMLSpanElement>(null);
  const managedBackRef = useRef<HTMLDivElement>(null);
  const origin = useRef('');
  const handoff = useFocusHandoff();
  const focusManagedDetail = (id: string) => {
    origin.current = String(id || '');
    handoff(() => firstControl(managedBackRef.current));
  };
  const returnManagedFocus = () => handoff(() => {
    const root = managedRootRef.current?.parentElement;
    const row = Array.from(root?.querySelectorAll('[data-gd-managed-id]') || [])
      .find(el => el.getAttribute('data-gd-managed-id') === origin.current);
    return firstControl(row) || firstControl(root);
  });
  /** Entering the full-screen library: the first game, not the search field four rows above it. Games that load late take the focus only while it still sits in the search field where the mount put it. */
  const arriveOnGames = () => {
    const root = () => managedRootRef.current?.parentElement;
    handoff(() => firstControl(root()?.querySelector('[data-gd-managed-games]')), () => {
      const search = root()?.querySelector('[data-gd-library-search]'), now = search ? focusedIn(search.ownerDocument) : null;
      return !!now && !!search && search.contains(now) && !now.matches('button');
    });
  };
  return { managedRootRef, managedBackRef, focusManagedDetail, returnManagedFocus, arriveOnGames };
}
