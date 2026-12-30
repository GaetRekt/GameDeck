/** The pictures of a tile of the Catalogue (« Tous les jeux », the Selection's shelves): the game's own only — IGDB,
 * SteamGridDB, Steam's CDN (storeGameModel.gameShot) —, never a download site's banner (Black Ops 4's tile showed
 * steamrip.com's 920 × 430 banner over IGDB's picture). Pure: the tile hands in Steam's capsule and what failed to load. */
import { gameShot } from './storeGameModel';
import { otherAppPicture } from './storeSourceFacts';

type Art = { cover?: string; header?: string; hero?: string };
/** The tile's main picture: Steam's portrait capsule, then the game's cover — after Steam's fixed portrait when the cover is IGDB's,
 * a 3 : 4 whose title loses its edges in a 2 : 3 frame —, and only then a wide picture. */
export function tilePicture(art: Art | undefined, appid: number, capsule: string | undefined, failed: (url: string) => boolean = () => false): string {
  const portrait = appid > 0 ? 'https://steamcdn-a.akamaihd.net/steam/apps/' + appid + '/library_600x900_2x.jpg' : '';
  const igdb = /^https:\/\/images\.igdb\.com\//.test(String(art?.cover || ''));
  const candidates = [capsule, ...(igdb ? [portrait, art?.cover] : [art?.cover, portrait]), art?.header, art?.hero].map(gameShot).filter((url) => url && !otherAppPicture(url, appid));   // never the cover of the number the row had before (« Call of Duty® »)
  return candidates.find((url) => !failed(url)) || '';
}
