/** The ways the console has, or can have, a game of the Catalogue, in the store's one order (src/shared/storeOffers.ts, the same in
 * Découvrir): what its tile says, what the scene offers, what X does and the first cell of its sheet are all read from them.
 * The Catalogue offers its sources only: Steam's store (a price, a promotion, « Voir sur Steam », « Obtenir ») is Découvrir's, never
 * here; what the player has by Steam (installed, on its way, owned) is their state, and it stays said. */
import { orderWays, wayVerb, type PreferPlace, type Way } from '../shared/storeOffers';
import { stores } from './novaStores';
import { steamInstalled } from './catalogHere';
import { filesGone, tileSteamNumber } from './storeSourceFacts';
import { ownedInSteamLibrary, steamComing } from './steamOwnership';
import { tr } from './i18n';

let kept = '', liked: PreferPlace = 'auto';
/** The source the player prefers, as Découvrir keeps it (« Source préférée »), while the plugin that has that choice is there. « Magasin
 * Steam » is « Automatique » here: Steam's store is Découvrir's, the Catalogue offers its sources only. */
export function preferPlace(): PreferPlace {
  try {
    const said = stores().some((s) => s.id === 'steam') ? localStorage.getItem('nova-home-prefs') || '' : '';
    if (said !== kept) { kept = said; liked = 'auto'; liked = ({ gamedeck: 'catalog', romdeck: 'consoles', skullkey: 'shop' } as Record<string, PreferPlace>)[JSON.parse(said || '{}')?.discoverPrefer] || 'auto'; }
  } catch { return 'auto'; }
  return liked;
}
export type GameWay = Way & { id: 'catalog' | 'library' | 'steam'; /** in the library, its files gone: its page repairs it */ gone?: true };
/** `entry`: the Catalogue's own page of the game once read, null when it has none. */
export function gameWays(game: any, o: { here?: boolean; installing?: number; entry?: any }): GameWay[] {
  const app = tileSteamNumber(game), { entry } = o, gone = filesGone(entry || game), installed = !!(entry || game).installed && !gone, update = installed && !!(entry || game).update_available;
  const onSteam = !installed && steamInstalled(app);
  const ways: GameWay[] = [{ id: 'catalog', place: 'catalog', ...(gone ? { gone: true as const } : {}), state: update ? 'update' : installed ? 'installed' : entry === null && /^gd-/.test(String(game.id)) ? 'unavailable' : 'available' }];
  // an update under way: the download first, the copy that plays beside it
  if (o.installing !== undefined) installed ? ways.push({ id: 'catalog', place: 'catalog', state: 'installing' }) : (ways[0].state = 'installing');
  if (onSteam) ways.push({ id: 'steam', place: 'steam', state: 'installed' });
  else if (o.here && !installed) ways.push({ id: 'library', place: 'library', state: 'installed' });
  if (!onSteam && !installed && steamComing(app)) ways.push({ id: 'steam', place: 'steam', state: 'installing' });
  else if (!onSteam && !installed && ownedInSteamLibrary(app)) ways.push({ id: 'steam', place: 'steam', state: 'owned' });
  return orderWays(ways, (w) => w, preferPlace());
}
export type TileVerb = { id: 'play' | 'transfer' | 'library' | 'store' | 'install'; word: string };
/** What X does at once with a game: its first way, in the store's words. */
export function firstVerb(ways: readonly GameWay[]): TileVerb {
  const w = ways[0], id = w.state === 'installing' ? (w.place === 'steam' ? 'library' : 'transfer') : w.state === 'installed' || w.state === 'update' ? 'play' : w.state === 'owned' ? 'library' : w.place === 'steam' ? 'store' : 'install';
  if (w.gone && id === 'install') return { id, word: tr('Voir la fiche', 'View game') };
  return { id, word: wayVerb(w, tr(true, false)) || tr('Voir la fiche', 'View game') };
}
