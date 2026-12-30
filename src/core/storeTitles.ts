/** The titles of the Store's shelves and collections
 * come from GameSourceHub, written in French. Shown in English when Steam is, from this table of known titles; a title
 * the table does not know stays as it came. Matched without case, spaces, non-breaking spaces or the kind of dash. */
import { isFrench } from './i18n';

const EN: Record<string, string> = {
  'ajouts récents': 'Recently added',
  'dernières sorties': 'Latest releases',
  'à plusieurs en coopération': 'Co-op with friends',
  'sur le même écran': 'On the same screen',
  'récemment ajoutés': 'Recently added',
  'meilleures ventes steam': 'Steam top sellers',
  'sorties récentes appréciées': 'Well-liked recent releases',
  'à venir sur pc': 'Upcoming on PC',
  'sorties récentes': 'Recent releases',
  'mieux notés': 'Top rated',
  'coopération': 'Co-op',
  'écran partagé': 'Split screen',
};

export const titleKey = (title: string) => String(title || '').replace(/[  ]/g, ' ').replace(/\s*[-–—]\s+/g, ' — ').replace(/\s+/g, ' ').trim().toLowerCase();

/** « À découvrir » and « Découvrir » are NovaHome's words (its merged store); GameSourceHub's
 * shelf of that name is said otherwise in the Catalogue and in what GameDeck gives to the merged store. */
// « Top 50 » beside « 8 jeux »: the number contradicts the count
const RENAMED: Record<string, [string, string]> = {
  'pic de joueurs steam sur 24 h': ['Les plus joués sur Steam', 'Most played on Steam'],
  'regardés sur twitch sur 24 h': ['Les plus regardés sur Twitch', 'Most watched on Twitch'],
  'à venir — listes de souhaits steam': ['Les plus souhaités sur Steam', 'Most wishlisted on Steam'],
  'récemment ajoutés au catalogue': ['Récemment ajoutés au Catalogue', 'Recently added to the Catalog'],
  'top 50 du catalogue': ['Les mieux classés du Catalogue', 'Top of the Catalog'],
  'à découvrir': ['Pioché dans le Catalogue', 'Picked from the Catalog'],
  'découvrir': ['Pioché dans le Catalogue', 'Picked from the Catalog'],
  // what a list means to a player, never the service that keeps it
  'consultés sur igdb': ['Les plus consultés', 'Most viewed'],
  'envies de jouer sur igdb': ['Les plus attendus', 'Most wanted'],
  'en cours — listes igdb': ['Beaucoup y jouent', 'Being played now'],
  'mieux notés sur igdb': ['Les mieux notés', 'Top rated'],
};

/** The title of a shelf or a collection, in the language of Steam. */
export function storeTitle(title: string, french: boolean = isFrench): string {
  const renamed = RENAMED[titleKey(title)];
  if (renamed) return renamed[french ? 0 : 1];
  return unitTogether(french ? title : (EN[titleKey(title)] || title));
}

/** The lists a player chooses by mood, under the shelves: two rows at most, those the shelves above already show and the
 * measures of a service (a peak of players, what is watched, wishlists) left out. `shelves`: the titles on screen. */
const SAME: Record<string, string> = { 'ajouts récents': 'récemment ajoutés au catalogue', 'dernières sorties': 'sorties récentes', 'sur le même écran': 'écran partagé', 'à plusieurs en coopération': 'coopération', 'mieux notés sur igdb': 'mieux notés' };
const MEASURES = new Set(['pic de joueurs steam sur 24 h', 'regardés sur twitch sur 24 h', 'à venir — listes de souhaits steam']);
export function moodsShown<T extends { title: string; available?: boolean }>(lists: readonly T[], shelves: readonly string[], most = 8, french: boolean = isFrench): T[] {
  const there = new Set(shelves.map(titleKey)), shown = (title: string) => there.has(titleKey(storeTitle(title, french)));
  return lists.filter((l) => { const key = titleKey(l.title); return l.available !== false && !MEASURES.has(key) && !shown(l.title) && !(SAME[key] && shown(SAME[key])); }).slice(0, most);
}

/** A number never leaves its unit at a line's end (« 24 / h » on two lines); charter § 9. */
export const unitTogether = (text: string) => String(text || '').replace(/(\d) (h|min|j|s|Go|Mo|To|GB|MB|TB|%)(?=$|[\s.,;:!?)])/g, '$1\u00a0$2');
