import { useSyncExternalStore } from 'react';
import { requestedStoreEntry, subscribeStoreEntry } from './storeNavigation';
/** Explicit menu/shortcut activation resets a mounted Store, not ordinary Back navigation. */
export function useStoreEntryListener() {
  return useSyncExternalStore(subscribeStoreEntry, requestedStoreEntry, requestedStoreEntry);
}
