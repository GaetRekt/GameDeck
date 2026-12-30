/** Advisory metadata from GSH's bounded 0.1.206+ SQLite batch endpoint.
 * Never promote remote IDs, titles or releases into an install identity. */
import { mergeArtwork } from './artworkRoles';
export function metadataAliasForCard(card: any): string {
  const id = String(card?.id || '');
  if (/^pc:[A-Za-z0-9:._/-]{1,170}$/.test(id)) return id;
  const appid = Number(card?.store_appid || 0);
  if (Number.isSafeInteger(appid) && appid > 0 && appid < 0x80000000) return `pc:steam:${appid}`;
  return /^[A-Za-z0-9][A-Za-z0-9:._/-]{0,179}$/.test(id) ? id : '';
}
export function mergeDiscoveryMetadata(card: any, reply: any, alias: string): any {
  if (!card || !reply?.ok || !Array.isArray(reply.items) || !alias) return card;
  const entry = reply.items.find((x: any) => x && x.requested_id === alias);
  const remote = entry?.presentation;
  if (!remote || typeof remote !== 'object') return card;
  // Only presentation properties may change: name, local game id and install
  // decisions always come from the verified GameDeck catalogue.
  const result = { ...card };
  const fields = ['description', 'genres', 'platforms', 'developers', 'publishers',
    'themes', 'game_modes', 'screenshots', 'release_date', 'rating',
    'franchises', 'collections', 'player_perspectives', 'coop', 'multiplayer'];
  for (const key of fields) {
    const value = remote[key];
    if (Array.isArray(value) ? value.length > 0 : (typeof value === 'string' ? value.length > 0 : !!value)) {
      if (!(Array.isArray(result[key]) ? result[key].length > 0 : result[key])) result[key] = value;
    }
  }
  if (remote.artwork && typeof remote.artwork === 'object') {
    Object.assign(result,mergeArtwork(card,remote));
  }
  return result;
}
