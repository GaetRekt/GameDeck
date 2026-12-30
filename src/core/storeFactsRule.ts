/** THE STORE'S RULE OF FACTS — GameDeck's door to it. The rule itself, and every text of Steam it shapes, live in ONE file shared
 * byte for byte with NovaHome (Découvrir): src/shared/storeText.ts, tested by tests/shared/test_storeText_*.py (identical in
 * both repositories, on the 194 real short descriptions of Steam). Both plugins apply it the same way:
 *  - « Presse »: the Metacritic score of Steam's store when Steam gives one, else IGDB's aggregated rating rounded — never both;
 *  - « Avis des joueurs »: Steam's label translated and agreed (« Très positif », « Plutôt positif »…), its share and its count;
 *  - genres: Steam's store's in the language of Steam when the game is on Steam, else IGDB's translated (one table);
 *  - developer and publisher: Steam's, each company named once (« Développement et édition : FromSoftware » when the same);
 *  - the date: Steam's release date, « 24 février 2022 »; a title naming its year keeps it (RE4 2005), the same at both doors;
 *  - the description: Steam's short one in the language of Steam, its slogan and shouts in capitals left out, never a text
 *    badly written or announcing a platform, the reader's typography (« » in French, “ ” in English);
 *  - the qualities: Steam's store's (its modes, its controller and the Steam Deck's verdict, the languages with subtitles);
 *  - the game's logo when there is one, else its title.
 * Here: the names GameDeck's modules already use, each the shared module's own function, and the sizes of the Catalogue. */
import { sizeWriter } from './sizeUnits';
import * as T from '../shared/storeText';

export const REVIEW_WORDS = T.REVIEW_LABELS;
export type Reviews = { pct: number; count: number; score?: number };
const num = (v: unknown): number | undefined => (typeof v === 'number' && Number.isFinite(v) ? v : undefined);
export const reviewScore = T.reviewScore;
/** « Très positif, 93 % sur 612 345 » (the table's « Avis des joueurs »). */
export const reviewsWords = (r: Partial<Reviews> | null | undefined, fr: boolean, locale?: string) => T.reviewsRow(r, fr, locale);
/** « Avis très positifs (93 %) » (a scene's line). */
export const reviewsShort = (r: Partial<Reviews> | null | undefined, fr: boolean) => T.reviewsShort(r, fr);
/** « Presse »: Steam's Metacritic when given, else IGDB's critics (three at least when their count is known); 0 for none. */
export const pressScore = (steamMetacritic: unknown, igdbRating: unknown, igdbCount?: unknown, onSteam = false, steamKnown = true): number =>
  T.pressScore({ onSteam, steamKnown, steam: steamMetacritic, igdb: igdbRating, igdbCount }) || 0;
export const companyName = T.companyName;
export const companies = T.companies;
/** The table's lines of who made the game, as [label, value]. */
export const companyRows = (developers: unknown, publishers: unknown, fr: boolean): [string, string][] => T.companyRows(developers, publishers, fr).map((r) => [r.label, r.value]);
export const sceneCompany = T.sceneCompany;
export const badlyWritten = T.badlyWritten;
export const wholeSentences = T.wholeSentences;
export const aboutText = T.aboutText;
export const textLanguage = T.textLanguage;
export const announces = T.announces;
export const titleYear = (title: unknown): number => T.titleYear(title) || 0;
/** The description by the rule (T.aboutShown): Steam's short text (never its English one for a French console), else the
 *  sources' in the reader's language; in the reader's typography. '' for none. */
export function aboutShown(steamShort: unknown, steamIsEnglish: boolean, sources: unknown[], fr: boolean, max = 600, title = ''): string {
  const steam = fr && steamIsEnglish ? undefined : steamShort, given = sources.filter((x): x is string => typeof x === 'string'), key = JSON.stringify([fr, max, title, steam, given]);
  let said = shownAbouts.get(key);
  if (said === undefined) {
    said = T.aboutShown({ steam, sources: given, title, max }, fr);
    if (shownAbouts.size >= 64) shownAbouts.delete(shownAbouts.keys().next().value!);
    shownAbouts.set(key, said);
  }
  return said;
}
/** The last descriptions chosen: a sheet reads the same texts for its scene, its cells and its paragraphs (5 ms each on a console). */
const shownAbouts = new Map<string, string>();
export const aboutByRule = aboutShown;
/** A paragraph in the reader's typography (T.steamTypo). */
export const typography = (p: string, fr: boolean, title = '') => T.steamTypo(p, fr, title);
/** Steam's genres as its store gives them in Steam's language (three at most). */
export const steamGenres = (raw: unknown): string[] => T.steamGenres(raw, 3);

const formats = new Map<string, Intl.NumberFormat>();
const numbers = (fr: boolean, digits: 0 | 1): Intl.NumberFormat => {   // made once: a page of tiles writes thirty sizes
  const key = `${fr}${digits}`, made = formats.get(key) || new Intl.NumberFormat(fr ? 'fr-FR' : 'en-US', { maximumFractionDigits: digits, minimumFractionDigits: 0 });
  formats.set(key, made); return made;
};
/** A size in the reader's words: « 112 Go », « 4,4 Go », « 512 Mo » / « 112 GB »; '' for nothing (Découvrir's sizeWords: counted
 *  as Steam counts, 1024 by 1024, so that a tile, the install's window and the downloads say the same figure; the units written by core/sizeUnits, the one file that writes them). */
export function sizeWords(bytes: unknown, fr: boolean): string {
  const b = num(bytes);
  if (!b || b < 1) return '';
  const u = sizeWriter(fr).units, gb = b / 1024 ** 3;
  const n = (x: number, d: 0 | 1) => numbers(fr, d).format(x);
  if (gb < 1) { const mb = Math.max(1, Math.round(b / 1024 ** 2)); return `${n(mb, 0)} ${u[2]}`; }
  return `${n(gb, gb < 10 ? 1 : 0)} ${u[3]}`;
}
/** « 112 Go », or « 34 à 74 Go » for a catalogue's versions; '' when the range is wider than twelve times (it then holds
 *  other things than one game: Découvrir's SIZE_SPREAD). */
export function sizeRange(s: { min?: number; max?: number; estimate?: boolean } | undefined, fr: boolean): string {
  const min = num(s?.min), max = num(s?.max);
  if (!min) return '';
  if (!max || sizeWords(max, fr) === sizeWords(min, fr)) return (s?.estimate ? '≈\u00a0' : '') + sizeWords(min, fr);   // Steam's « Storage »: an estimate
  if (max > 12 * min) return '';
  const a = sizeWords(min, fr), b = sizeWords(max, fr), unit = (x: string) => x.split(' ').pop();
  const from = unit(a) === unit(b) ? a.split(' ').slice(0, -1).join(' ') : a;
  return fr ? `${from} à ${b}` : `${from} to ${b}`;
}
/** The start of a description, for a place that shows a few lines of it: whole sentences, up to the first heading. */
export function aboutStart(text: unknown, max = 400): string {
  const lines = String(text || '').split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
  const heading = lines.findIndex((l, i) => i > 0 && l.length < 90 && !/[.!?…]["»”)]?$/.test(l));
  return T.aboutText(lines.slice(0, heading > 0 ? heading : undefined).join('\n'), max);
}
