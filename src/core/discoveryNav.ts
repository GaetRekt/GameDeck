/** Where the player was in the Selection: its filters, its page, the tile that had the focus. A module of its own, without
 * the screen: the session of the full-screen Catalogue, which is loaded with Steam, forgets it at an explicit entry. */
const EVERYTHING = { collection: '', search: '', genre: 'all', source: 'all', platform: 'all', sort: 'recent', page: 0, mode: 'home', filtersOpen: false };
const NOWHERE = { id: '', slot: 0, page: 0, mode: 'home', shelf: '' };
/** `entered`: the Catalogue was opened from outside — its home is then asked again behind the one kept. */
export const discoveryNav = { last: { ...EVERYTHING }, focus: { ...NOWHERE }, entered: false };
export function resetDiscoveryNavigation() {
  discoveryNav.last = { ...EVERYTHING, sort: discoveryNav.last.sort };
  discoveryNav.focus = { ...NOWHERE };
  discoveryNav.entered = true;
}
