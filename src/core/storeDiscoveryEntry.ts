import { discoveryCards } from './discoveryResponse';
import { openRequestedStoreEntry } from './storeNavigation';
import type { Card } from './storeTile';

export const DISCOVERY_ENTRY_EVENT = 'gamedeck-open-discovery-game';
/** Why a game's sheet is opened from outside: `install`, its install question opened at once (the merged store's « Installer
 *  avec le Catalogue »); `returnTo: 'nova'`, B in that question and an install started go back to the merged store. */
export type DiscoveryIntent = { intent?: 'install'; returnTo?: 'nova' };
let pending: Card | null = null;
let pendingIntent: DiscoveryIntent = {};

/** Session-only, presentation-only entry: no remote URI becomes an install source. */
export function openDiscoverySuggestion(value: unknown, o?: DiscoveryIntent): boolean {
  const card = discoveryCards([value])[0];
  if (!card || !/^[A-Za-z0-9][A-Za-z0-9:_-]{0,179}$/.test(card.id)) return false;
  pending = card;
  pendingIntent = { ...(o?.intent === 'install' ? { intent: 'install' as const } : {}), ...(o?.returnTo === 'nova' ? { returnTo: 'nova' as const } : {}) };
  if (!openRequestedStoreEntry('catalog-discovery')) { pending = null; pendingIntent = {}; return false; }
  window.dispatchEvent(new CustomEvent(DISCOVERY_ENTRY_EVENT));
  return true;
}
export function consumeDiscoverySuggestion(): Card | null {
  const card = pending; pending = null; return card;
}
/** The intent of the last entry, taken once (read after consumeDiscoverySuggestion). */
export function consumeDiscoveryIntent(): DiscoveryIntent {
  const o = pendingIntent; pendingIntent = {}; return o;
}
