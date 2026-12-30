/** What GameDeck tells the console's merged store of a game beyond its tile (contract nova.stores, revision 4): how sure its
 * keys are, its year, whether it is being installed, and the facts of its sheet (`details`). Read from the local catalogue
 * only — never a network call, never per press.
 *
 * - Edition words: the same list as the reader's (NovaHome's storeMerge `editionOf`): two titles with different sets of them
 *   are two products. A row named with an edition word its identity's name lacks (« … The Complete Edition » bound to the
 *   game's identity) gives neither the identity's Steam number nor its IGDB id: a declared key never carries an edition across.
 * - The year: the one most of the identity's releases give (the earliest on a tie).
 * - The sheet's facts: the identity's (its enrichment), else what most releases say; a text only in the language asked (IGDB's
 *   summary is English, so French gets none); the size is the range of the versions offered, add-ons left out.
 * - Pictures and text of the GAME only: a screenshot is IGDB's, SteamGridDB's or Steam's — never a download site's banner
 *   (the enrichment of a game known by its releases mixes « Undertale Pre-Installed », « … Reviews » of ankergames.net with
 *   IGDB's); a summary is never a release's notes (« Resident Evil 4 Gold Edition Notes: - Items contained… »). */
import { transferProgressValue } from './transferProgressState';
import { versionWords } from './i18n';
import { aboutShown, companies, companyName, pressScore } from './storeFactsRule';
import { genresByRule, genresOf, nameTypo, sourceModes, splitNames, versionWords as buildOrVersion } from '../shared/storeText';

const EDITION_WORDS: readonly [string, string][] = [['game of the year', 'goty'], ['goty', 'goty'], ['director s cut', 'directors cut'], ['directors cut', 'directors cut'],
  ['special edition', 'special edition'], ['next gen', 'next gen'], ['remastered', 'remastered'], ['remaster', 'remastered'], ['remake', 'remake'],
  ['definitive', 'definitive'], ['anniversary', 'anniversary'], ['complete', 'complete'], ['deluxe', 'deluxe'], ['ultimate', 'ultimate'], ['enhanced', 'enhanced'],
  ['redux', 'redux'], ['hd', 'hd'], ['reloaded', 'reloaded'], ['collection', 'collection'], ['trilogy', 'trilogy'], ['royal', 'royal'], ['classic', 'classic'],
  ['legacy', 'legacy'], ['engine', 'engine'], ['re3', 're3'], ['revc', 'revc']];
/** A Greek letter that stands for a word of a name (« NINJA GAIDEN Σ2 » is « Ninja Gaiden Sigma 2 »), never one inside a word:
 *  the backend's own rule (steam_live_names.plain). */
const GREEK: Record<string, string> = { α: 'alpha', β: 'beta', γ: 'gamma', δ: 'delta', λ: 'lambda', π: 'pi', σ: 'sigma', ς: 'sigma', φ: 'phi', χ: 'chi', ψ: 'psi', ω: 'omega' };
const GREEK_ALONE = new RegExp(`(?<!\\p{L})[${Object.keys(GREEK).join('')}](?!\\p{L})`, 'gu');
const plain = (title: string) => {
  let t = String(title || '').replace(/[™®©]/g, '').normalize('NFKD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(GREEK_ALONE, (c) => ` ${GREEK[c]} `);
  t = t.replace(/[^\p{L}\p{N}]+/gu, ' ').trim().replace(/\s+/g, ' ');
  return t.startsWith('the ') ? t.slice(4) : t;
};
/** A title as two names of the same game compare: accents, marks, punctuation and a leading « The » left out. */
export const plainTitle = (title: string) => plain(title);
/** The collection Steam sells an older game in, at the end of its name (« NINJA GAIDEN Σ [NINJA GAIDEN: Master Collection] »),
 *  and the year a name says (« Resident Evil 2 (1998) »): neither is a word of the game's name (steam_live_names.bare). */
const SOLD_IN = /(\S)\s*\[[^[\]]*\b(?:collection|trilogy|anthology|compilation)\b[^[\]]*\]\s*$/i, NAMED_YEAR = /(\S)\s*\(((?:19|20)\d\d)\)\s*$/;
const unsold = (title: unknown) => String(title || '').replace(SOLD_IN, '$1');
/** The name two games are compared by. */
export const bareTitle = (title: unknown): string => plain(unsold(title).replace(NAMED_YEAR, '$1'));
/** The year a name says, undefined without one. */
export const namedYear = (title: unknown): number | undefined => { const m = NAMED_YEAR.exec(unsold(title)); return m ? Number(m[2]) : undefined; };
/** A catalogue title written for another reader than the console's (« Антология GTA (…) », « Игры на движке Doom »): more
 *  than two letters of another script than Latin — a Greek letter of a name (« NINJA GAIDEN Σ ») is not. */
export function foreignTitle(title: string): boolean {
  const others = String(title || '').match(/(?!\p{Script=Latin})\p{L}/gu) || [];
  return others.length > 2;
}
/** A title whose letters were lost on the way, each one left as « ? » (« Ninja Gaiden ? » for « Σ », « Ninja Gaiden ?2 »,
 *  « 1/2 Summer /???????? »): a « ? » glued to a letter or a digit after it, two or more together, or one alone after a space
 *  at the end of a title that asks nothing (« Who Wants to Be a Millionaire? » and « Qui veut gagner des millions ? » ask). */
export function lostLetters(title: string): boolean {
  const t = String(title || '').trim();
  if (/\?{2,}|\?[\p{L}\p{N}]/u.test(t)) return true;
  return /\s\?$/.test(t) && !/^(?:qui|que|quoi|où|ou|quand|comment|pourquoi|combien|est-ce|who|what|where|when|why|how|which|do|does|are|is|can|will)\b/i.test(t);
}
/** A title cut short by its source: an opening parenthesis or bracket never closed (« Tomb Raider II Gold (Tomb Raider 2
 *  Starring Lara Croft + Golden Mask ») loses that unclosed part; so does an abbreviation of its own first words at its end
 *  (« Grand Theft Auto (GTA) »); a well-formed title stays as it is. */
export function closedTitle(title: string): string {
  let t = String(title || '').replace(/\s+/g, ' ').trim();
  // a source's own mention before the name, its bracket opened or not (« [В разработке] Bodycam », « В разработке] Bodycam »)
  const mention = /^(\[?)([^\][()]{1,40})\]\s*(?=\p{L}|\d)/u.exec(t);
  if (mention && (!mention[1] || foreignTitle(mention[2]))) t = t.slice(mention[0].length);   // « [REC] Shutter » is a name
  for (let i = 0; i < 4; i++) {
    const open = Math.max(t.lastIndexOf('('), t.lastIndexOf('['));
    if (open < 0 || /[)\]]/.test(t.slice(open))) break;
    t = t.slice(0, open).replace(/[\s:,;–—-]+$/, '').trim();
  }
  const short = /^(.+?)\s*\((\p{Lu}{2,6})\)$/u.exec(t);
  if (short && (short[1].match(/[\p{L}\p{N}]+/gu) || []).map((w) => w[0]).join('').toLocaleUpperCase().startsWith(short[2])) return short[1];
  return t;
}
/** A game's title, never a release's — « Legend of Zelda: Ocarina of Time – v1.1.1 + Switch 2
 * Emulator » is « Legend of Zelda: Ocarina of Time », « God of War III (+RPCS3) [From 13.3 GB] » « God of War III ». What
 * follows a version, a bracket, « (+ », a parenthesis opened on a number or a « + » that adds what a release brings (its
 * emulator, its DLCs, an update, a fix) goes; a year in parentheses (« Resident Evil 2 (2019) ») and what makes another
 * product (« Resident Evil 4 + HD Project », « Remake », « Definitive Edition ») stay. A title that would be empty stays. */
const EXTRAS = String.raw`(?:(?:\d+\s+)?(?:all\s+)?(?:dlcs?|updates?|bonus|ost|soundtrack|multiplayer|online|crack|fix(?:es)?|mods?|patch(?:es)?|widescreen|gtagarage|rpcs3|yuzu|ryujinx|cemu|dolphin|pcsx2|ppsspp|citra|xenia|shadps4|vita3k|[\w.-]+\s+(?:\d+\s+)?emulator|emulator)\b)`;
const CUT = new RegExp(String.raw`\s(?:[–—-]\s+v?\d|\+\s*${EXTRAS})|\(\+|\[|\((?!(?:19|20)\d\d\))(?:v|build|b)?\s?\d`, 'i');
/** Who made the release, or its version, in parentheses at the end (« (TriAevum) », « (ZeldaWWHDRecomp) », « (Longshot 4.1.0) »): one
 *  word with a capital inside, or a name and its version. */
const MADE_BY = /(?:\s*\((?:[\w.-]*\p{Ll}\p{Lu}[\w.-]*|[^()]{0,30}\s[vV]?\d+(?:\.\d+)+)\))+$/u;
/** « Mass Effect 2 (2010) Edition »: the word of an edition whose name was lost, after the year. */
const NO_EDITION = /(\((?:19|20)\d\d\))\s+edition$/i;
export function gameTitle(raw: string): string {
  const text = String(raw || '').replace(/\s+/g, ' ').trim().replace(NO_EDITION, '$1');
  const cut = text.search(CUT);
  const kept = (cut > 0 ? text.slice(0, cut) : text).replace(MADE_BY, '').replace(/[\s:–—-]+$/, '').trim();
  return kept.length >= 2 ? kept : text;
}

/** The title the console shows of a catalogue row: closed (closedTitle), in the console's alphabet and whole — '' when only
 *  a title of another alphabet, or one whose letters were lost (lostLetters), is known (no IGDB or Steam name to take instead: the row is no game of the merged store). */
export function readableTitle(title: string): string {
  const t = closedTitle(title);
  return t && !foreignTitle(t) && !lostLetters(t) ? t : '';
}
/** A title that names a package of a game, not the game (« HITMAN 3: The Disruptor Pack / HITMAN World of Assassination »,
 *  « Ninja Gaiden: Master Collection »): a pack, a season pass, a soundtrack, a collection or anthology of several games, or
 *  two names joined by « / ». Such a row is never joined to one Steam game by its Steam number. */
export function packageTitle(title: string): boolean {
  const t = String(title || '');
  return /\s\/\s/.test(t) || /\b(?:pack|season pass|expansion pass|soundtrack|collection|anthology|compilation|bundle)\b/i.test(t);
}
/** The edition words of a title, as the reader compares them (« + » followed by a word counts as one). */
export function editionOf(title: string): string {
  const n = ` ${plain(unsold(title))} `;
  const out = new Set<string>();
  for (const [w, k] of EDITION_WORDS) if (n.includes(` ${w} `)) out.add(k);
  if (/\+\s*[\p{L}\p{N}]/u.test(String(title || ''))) out.add('+');
  return [...out].sort().join(',');
}
/** Whether `title` has an edition word that `name` (its identity's) has not. */
export function editionBeyond(title: string, name: string): boolean {
  const own = editionOf(title), theirs = new Set(editionOf(name).split(',').filter(Boolean));
  return own.split(',').filter(Boolean).some((w) => !theirs.has(w));
}

/** The library has the game and its files are no longer on the console (removed by hand, or with their folder): no tile, sheet nor other
 * store says « Installé » of it, and its page offers the repair. A game whose drive is unplugged is not one of them. */
export const filesGone = (x: any): boolean => !!x && !!x.installed && (x.files_gone === true || x.installation_state === 'missing');

const ADD_ON_KINDS = new Set(['dlc', 'language_pack', 'bonus_content']);
/** A release that is an add-on by its source's data (as the backend's search_platforms._add_on_release). */
export function addOnRelease(s: any): boolean {
  if (!s || typeof s !== 'object') return false;
  const kinds = [s.package_type, s.content_kind].map((k) => String(k || '').trim().toLowerCase().replace(/-/g, '_'));
  const role = String(s.content_role || '').trim().toLowerCase().replace(/-/g, '_').split('_');
  return kinds.some((k) => ADD_ON_KINDS.has(k)) || role.includes('dlc') || (s.requires_base_game === true && s.includes_base_game !== true);
}
/** Whether a row is an add-on — the backend's word for it (`add_on`, every release says so), or a card's own kind
 * (GameSourceHub's `package_type`, a feed's `content_kind`); never a word of its title. */
export function addOn(x: any): boolean {
  if (!x || typeof x !== 'object') return false;
  if (x.add_on === true) return true;
  return [x.package_type, x.content_kind].some((k) => typeof k === 'string' && ADD_ON_KINDS.has(k.trim().toLowerCase().replace(/-/g, '_')));
}
const releasesOf = (x: any): any[] => (Array.isArray(x?.sources) ? x.sources : []).filter((s: any) => s && typeof s === 'object' && !addOnRelease(s));

const day = (v: unknown): { date: string; year: number } | null => {
  const m = typeof v === 'string' ? /^(\d{4})-(\d{2})-(\d{2})/.exec(v) : typeof v === 'number' && Number.isFinite(v) && v > 0 ? /^(\d{4})-(\d{2})-(\d{2})/.exec(new Date(v < 1e12 ? v * 1000 : v).toISOString()) : null;
  if (!m) return null;
  const year = Number(m[1]), month = Number(m[2]), d = Number(m[3]);
  return year >= 1950 && year <= 2100 && month >= 1 && month <= 12 && d >= 1 && d <= 31 ? { date: `${m[1]}-${m[2]}-${m[3]}`, year } : null;
};
/** The year most releases give (the earliest on a tie), the row's own date first; undefined when none says one. */
export function yearOf(x: any): number | undefined {
  const own = day(x?.release_date) || day(x?.first_release_date);
  if (own) return own.year;
  if (Number.isInteger(x?.year) && x.year >= 1950 && x.year <= 2100) return x.year;   // a card of the store: the backend's
  const count = new Map<number, number>();
  for (const s of releasesOf(x)) { const d = day(s.release_date); if (d) count.set(d.year, (count.get(d.year) || 0) + 1); }
  let best: number | undefined, n = 0;
  for (const [y, c] of count) if (c > n || (c === n && best !== undefined && y < best)) { best = y; n = c; }
  return best;
}

/** Whether the releases of one entry name two games of its name (« Resident Evil 2 (2019) » and « Resident Evil 2 (1999) »): nobody
 *  knows which of them it is, so neither its name nor its date says a year (the backend's game_year.mixed_years). */
export function mixedYears(x: any): boolean {
  const said = releasesOf(x).map((s) => namedYear(s.identity_title || s.title)).filter((y): y is number => !!y);
  return said.length > 0 && Math.max(...said) - Math.min(...said) > 1;
}
/** A name of the row, without the year nobody is sure of. */
export const sureTitle = (x: any, title: unknown): string => (mixedYears(x) ? String(title || '').replace(NAMED_YEAR, '$1') : String(title || ''));
const OLD_CONSOLE = /^(?:atari2600|s?nes|sms|pce|genesis|gb[ac]?|saturn|ps[x23p]|n64|dreamcast|gc|wii|nds|xbox(?:360)?|arcade)$/;
/** The year a game is from, the same at every door: the one its name says (Steam's « Resident Evil 4 (2005) »), else its
 *  identity's — never the day Steam began to sell it. */
export function originYear(x: any): number | undefined {
  const steam = namedYear(steamNameOf(x));
  if (steam) return steam;
  if (mixedYears(x)) return undefined;
  const year = namedYear(x?.title) ?? namedYear(x?.display_title);
  if (year) return year;
  // a pack of an old console's game is dated from the day it was put online (« Soulcalibur II + HD pack », 2026): no year
  const file = yearOf(x);
  return file && putOnline(x, file) ? undefined : file;
}
/** Whether this year of an old console's game is the day its pack was put online, not the year the game is from. */
export const putOnline = (x: any, year: number | undefined): boolean => !!year && year > 2016 && OLD_CONSOLE.test(String(x?.platform || ''));

const IGDB = /^[1-9]\d{0,9}$/;
/** The game's IGDB id: its identity's (`…:igdb:N`), the row's, else the one every release that gives one agrees on. */
export function igdbOf(x: any): string | undefined {
  const m = /(?:^|:)igdb:([1-9]\d{0,9})$/.exec(String(x?.identity || ''));
  if (m) return m[1];
  for (const v of [x?.igdb_id, x?.external_ids?.igdb_id]) if (IGDB.test(String(v ?? ''))) return String(v);
  const seen = new Set(releasesOf(x).map((s) => String(s.igdb_id ?? s.external_ids?.igdb_id ?? '')).filter((v) => IGDB.test(v)));
  return seen.size === 1 ? [...seen][0] : undefined;
}

/** Whether a job of the Catalogue still runs (queued, downloading, paused, verifying, installing, waiting for room). */
const ENDED = new Set(['installed', 'cancelled', 'canceled', 'complete', 'completed', 'error', 'failed', 'removed']);
export type Running = { job: string; progress?: number };
/** The Catalogue's games being installed, by catalogue id, from `get_torrent_jobs` (one read per answer). */
export function runningJobs(jobs: unknown): Map<string, Running> {
  const out = new Map<string, Running>();
  for (const j of Array.isArray(jobs) ? jobs : []) {
    const id = j && typeof j.catalog_id === 'string' ? j.catalog_id : '';
    if (!id || ENDED.has(String(j.status || '').toLowerCase()) || out.has(id)) continue;
    const p = transferProgressValue(j);
    out.set(id, { job: String(j.id || ''), ...(p === null ? {} : { progress: Math.max(0, Math.min(100, Math.round(p))) }) });
  }
  return out;
}

// ---- the facts of a sheet ------------------------------------------------------------------------------------------------

/** What is left of a name cut by its source: a legal form alone. */
const NO_COMPANY = /^(?:ltd|limited|inc|incorporated|llc|corp|corporation|gmbh|plc|s)\.?$/i;
const strings = (v: unknown, max: number): string[] => {
  const out: string[] = [];
  for (const x of Array.isArray(v) ? v : typeof v === 'string' ? [v] : []) {
    const s = String(typeof x === 'string' ? x : (x as any)?.name || '').replace(/[\u0000-\u001f\u007f]+/g, ' ').replace(/\s+/g, ' ').trim();
    if (s && !out.some((o) => o.toLowerCase() === s.toLowerCase())) out.push(s);
    if (out.length >= max) break;
  }
  return out;
};
/** What most releases give for a list field (`developers`, `genres`…), when the identity's enrichment has none. */
const mostGiven = (rel: any[], key: string): unknown => {
  const count = new Map<string, { n: number; v: unknown }>();
  for (const s of rel) { const v = s[key]; if (Array.isArray(v) && v.length) { const k = JSON.stringify(v); const c = count.get(k); count.set(k, { n: (c?.n || 0) + 1, v }); } }
  let best: { n: number; v: unknown } | undefined;
  for (const c of count.values()) if (!best || c.n > best.n) best = c;
  return best?.v;
};
/** A source's genres in the reader's language (IGDB's translated): a genre the table cannot translate stays out in French,
 *  unless French writes it the same; three at most. The Catalogue's sheet and `details` say the same. */
/** A source's genres (IGDB's) in the reader's words by the shared module's ONE table (« Plateformes », « Jeu de rôle »), three at
 *  most — the same words as Découvrir's for the same genres. */
export const genresIn = (raw: unknown, lang: 'fr' | 'en'): string[] =>
  genreWords(genresOf(strings(raw, 8).filter((g) => !/^(full version|pre[- ]installed game|repack|pc|windows|linux)$/i.test(g)), lang === 'fr'), lang === 'fr');
/** One word for a genre, Steam's: its games say « RPG », the games out of Steam said « Jeu de rôle » beside them. */
const ONE_WORD: Record<string, string> = { 'jeu de rôle': 'RPG', 'course automobile': 'Course', 'plateforme': 'Plateformes', 'hack and slash / beat’em up': 'Beat them all', "hack and slash / beat'em up": 'Beat them all' };
export const genreWords = (list: string[], fr: boolean): string[] =>
  [...new Set((Array.isArray(list) ? list : []).map((g) => (fr ? ONE_WORD[g.toLowerCase()] : g.toLowerCase() === 'role-playing' ? 'RPG' : '') || g))];
const majority = (rel: any[], test: (s: any) => boolean | undefined) => {
  const said = rel.map(test).filter((v) => v !== undefined);
  return said.length > 0 && said.filter(Boolean).length * 2 > said.length;
};
/** The companies of a source's list, each one whole and once in its place: what a source cut from a name at its « / » or its comma
 *  (« IO Interactive A », « LTD ») is no company; a publisher named among the developers beside the studio is the publisher
 *  (« Team NINJA, KOEI TECMO GAMES » and « Koei Tecmo » : Team NINJA made it, Koei Tecmo published it). */
export function sourceCompanies(developers: unknown, publishers: unknown): { developers: string[]; publishers: string[] } {
  const low = (n: string) => n.toLowerCase();
  const list = (v: unknown) => {
    const rows = (Array.isArray(v) ? v : [v]).flatMap((x) => splitNames(typeof x === 'string' ? x : (x as any)?.name)).map(companyName).filter((n) => n && !NO_COMPANY.test(n));
    return rows.filter((n, i) => rows.findIndex((o) => low(o) === low(n)) === i && !(/ A$/.test(n) && rows.some((o) => low(o) === low(n.slice(0, -2)))));
  };
  const house = (n: string) => plain(n).replace(/(?: (?:games?|entertainment|interactive|publishing|software|corporation|co))+$/, '');
  const made = list(developers), by = list(publishers), houses = new Set(by.map(house));
  const studios = made.filter((n) => !houses.has(house(n)));
  return { developers: studios.length ? studios : made, publishers: by };
}
/** The modes of a game out of Steam (the shared module's ONE table, sourceModes: IGDB's game modes and multiplayer details,
 *  the same keys as Steam's categories), the same for the Catalogue's sheet and the merged store's details; without them,
 *  what most releases say (co-op, online). */
export function rowModes(e: any, rel: any[] = []): string[] {
  const out = sourceModes(e?.game_modes ?? e?.modes, e?.multiplayer_modes);
  if (!out.length) {
    if (e?.coop === true || majority(rel, (s) => (typeof s.coop === 'boolean' ? s.coop : undefined))) out.push('coop');
    if (majority(rel, (s) => (s.online_play && typeof s.online_play === 'object' && typeof s.online_play.declared === 'boolean' ? s.online_play.declared : undefined))) out.push('online');
    if (!out.length && e?.multiplayer === true) out.push('multi');
  }
  return out.slice(0, 8);
}
const https = (u: unknown): string | undefined => {
  const v = typeof u === 'string' ? u : (u as any)?.url;
  if (typeof v !== 'string' || v.length > 1000) return undefined;
  try { const url = new URL(v); return url.protocol === 'https:' && !url.username && !url.password ? url.href : undefined; } catch { return undefined; }
};
/** The hosts of a game's own pictures: IGDB, SteamGridDB, Steam's CDN. A release's page (a download site, a forum) shows its
 *  own banners under the game's name: never a screenshot of the game. */
const GAME_PICTURE_HOSTS = /(?:^|\.)(?:images\.igdb\.com|steamgriddb\.com|steamstatic\.com|steampowered\.com|steamcdn-a\.akamaihd\.net)$/i;
/** A picture of the game itself (https, on one of those hosts), else undefined. */
export function gamePicture(u: unknown): string | undefined {
  const v = https(u);
  if (!v) return undefined;
  try { return GAME_PICTURE_HOSTS.test(new URL(v).hostname) ? v : undefined; } catch { return undefined; }
}
const pictures = (...lists: unknown[]): string[] => {
  for (const l of lists) {
    const got = [...new Set((Array.isArray(l) ? l : []).map(gamePicture).filter((u): u is string => !!u))].slice(0, 4);
    if (got.length) return got;
  }
  return [];
};
/** A text cut at the end of a sentence before `max` characters — never after an initial or a short abbreviation
 *  (« F.E.A.R. », « Mr. », « Dr. », « St. »); the whole text when it fits. */
export function sentencesWithin(text: string, max = 600): string {
  const t = String(text || '').replace(/[\u0000-\u001f\u007f]+/g, ' ').replace(/\s+/g, ' ').trim();
  if (t.length <= max) return t;
  let cut = -1;
  const end = /[.!?](?=\s+[A-ZÀ-Ý«"“])/g;
  for (let m = end.exec(t); m && m.index < max; m = end.exec(t)) {
    const before = t.slice(0, m.index + 1);
    if (/(?:^|[\s.])[A-Za-z]\.$/.test(before) || /(?:^|\s)(?:Mr|Mrs|Ms|Dr|St|Jr|Sr|vs|No|Vol)\.$/.test(before)) continue;
    cut = m.index + 1;
  }
  return cut > 0 ? t.slice(0, cut) : '';
}

/** What a release's page says of itself, not of the game: its notes (« Notes: - Items contained in this set… »), how it is
 *  packed or downloaded (repack, pre-installed, torrent, links, size, password), how to install it, what changed in it. */
const RELEASE_TEXT = /\bnotes?\s*:\s*[-–•*]|\bitems contained in this (?:set|bundle|pack)\b|\b(?:repack(?:ed)?|pre-?installed|torrent (?:files?|links?)|\.torrent\b|magnet link|direct download|download (?:links?|size|mirror)|mirrors?\s*:|how to install|installation (?:notes|instructions|steps)|release (?:notes|info(?:rmation)?)|change ?log|cracked by|crack (?:only|included|fix)|scene release|game version\s*:|(?:file|game|download) size\s*:|password\s*:|t[ée]l[ée]charg(?:er|ez|ement)\b|gratuitement|pr[ée]-?install[ée]|version compl[eè]te|lien de t[ée]l[ée]chargement|mot de passe\s*:)/i;
/** Whether a text is written in Latin letters (four of five at least): a Russian or a Chinese summary is not English. */
export function latinText(text: string): boolean {
  const letters = String(text || '').match(/\p{L}/gu) || [];
  const latin = letters.filter((c) => /\p{Script=Latin}/u.test(c)).length;
  return letters.length > 0 && latin * 5 >= letters.length * 4;
}
/** Whether a text is a release's own words rather than the game's summary. */
export function releaseText(text: string): boolean {
  return RELEASE_TEXT.test(String(text || ''));
}

/** A version as the scene and the store's details say it (i18n.versionWords: a dated build in words, never a size), never a
 *  raw build number (« 85615 », « 296.5968.49 »: the shared module's versionWords knows none of them) — '' then. */
export function shownVersion(raw: unknown, fr?: boolean): string {
  const v = versionWords(raw, fr);
  return v && !/\p{L}/u.test(v.replace(/^v(?=\d)/i, '')) && !buildOrVersion(v) ? '' : v;
}
/** What `get_catalog_entry` answered for `id`, or null: the game of that id, or — asked by the key of a card of the online
 *  catalogue (« pc:igdb:1077 », a shelf's game) — the local game the backend knows by that very identity. */
export const answeredEntry = (id: string, entry: any): any => (entry && typeof entry === 'object' && typeof entry.id === 'string'
  && (entry.id === id || (/^(?:pc:)?(?:steam|igdb|title):[0-9a-f]+$/.test(id) && /^gd-/.test(entry.id))) ? entry : null);
/** A catalogue entry (`get_catalog_entry`, or the row of an answer) as the contract's `Details` for item `id`, in `lang`. */
export function entryDetails(id: string, x: any, lang: 'fr' | 'en'): Record<string, unknown> {
  const e = x?.enrichment && typeof x.enrichment === 'object' ? x.enrichment : {};
  const rel = releasesOf(x);
  const out: Record<string, unknown> = { id, lang };
  // the identity's date, else the earliest a release gives in the year the tile says (originYear); none when nobody knows that year, nor the day the pack of an old console's game was put online
  const from = originYear(x), own = !from && (mixedYears(x) || putOnline(x, yearOf(x))) ? null : day(e.release_date) || day(x?.release_date);
  const dates = rel.map((s) => day(s.release_date)).filter((d): d is { date: string; year: number } => !!d && d.year === from);
  const first = own || dates.sort((a, b) => (a.date < b.date ? -1 : 1))[0];
  const titled = from ? namedYear(steamNameOf(x)) ?? namedYear(x?.title) : undefined;
  if (titled && (!first || Math.abs(first.year - titled) > 1)) out.released = { year: titled };   // the date of another release
  else if (first) out.released = { date: first.date, year: first.year, ...(Date.parse(first.date) > Date.now() ? { soon: true } : {}) };
  // who made it, by the store's rule of facts (storeFactsRule): each company once, without its legal form, two at most
  // (« FromSoftware, Inc. » → « FromSoftware »), as the Catalogue's sheet names them
  const named = (v: unknown) => { const c = companies(v), two = c.join(', '); return two.length <= 60 ? two : (c[0] || '').slice(0, 60); };
  const who = sourceCompanies(e.developers ?? x?.developers ?? mostGiven(rel, 'developers'), e.publishers ?? x?.publishers ?? mostGiven(rel, 'publishers'));
  const developer = named(who.developers), publisher = named(who.publishers);
  if (developer) out.developer = developer;
  if (publisher) out.publisher = publisher;
  const genres = genresIn(e.genres ?? x?.genres ?? mostGiven(rel, 'genres'), lang);
  if (genres.length) out.genres = genres;
  const modes = rowModes(e, rel);
  if (modes.length) out.modes = modes;
  // the size of the game, not of an update laid over it nor of a stub (BG3: « de 202 Mo à 160 Go » — a 202 MB
  // entry and four updates): whole versions only, a size under a tenth of their median left out
  const whole = rel.filter((s) => !/^(update|patch|fix|crack|hotfix)$/i.test(String(s.content_kind || '')));
  const given = whole.map((s) => Number(s.size_bytes)).filter((n) => Number.isSafeInteger(n) && n > 0 && n <= 2 ** 50).sort((a, b) => a - b);
  const median = given.length ? given[Math.floor(given.length / 2)] : 0;
  const sizes = given.filter((n) => n * 10 >= median);
  if (sizes.length) { const min = sizes[0], max = sizes[sizes.length - 1]; out.size = max > min ? { min, max } : { min }; }
  // a card of the online catalogue holds no version: the size the local catalogue gave it
  else if (!rel.length && Number.isSafeInteger(x?.size?.min) && x.size.min > 0) out.size = Number.isSafeInteger(x.size.max) && x.size.max > x.size.min ? { min: x.size.min, max: x.size.max } : { min: x.size.min };
  const versions = new Set(rel.map((s) => String(s.id || '')).filter(Boolean)).size;
  if (versions > 0) out.versions = Math.min(999, versions);
  // what looks like a version only, in `lang` for a dated build (« du 10 novembre 2026 »); never a size (« From 16.8 GB »)
  const installed = x?.installed ? shownVersion(x?.installed_version, lang === 'fr') : '';
  if (installed) out.version = installed.slice(0, 32);
  // « Presse »: the rule's (Steam's Metacritic when the entry kept it, else IGDB's critics, three at least) — the sheet's figure
  const press = pressScore(e.steam_metacritic ?? x?.steam_metacritic, e.aggregated_rating, e.aggregated_rating_count ?? 0);
  const critics = Number(e.aggregated_rating_count);
  if (press) out.rating = { kind: 'press', pct: press, ...(Number.isInteger(critics) && critics >= 3 ? { count: critics } : {}) };
  // the logo the sheet tries first without Steam's answer: Steam's own at its fixed path, else the source's
  const appid = Number(x?.store_appid || x?.steam_appid || 0);
  const logo = Number.isSafeInteger(appid) && appid > 0 && appid < 0x80000000 ? `https://steamcdn-a.akamaihd.net/steam/apps/${appid}/logo.png` : https(x?.artwork?.logo);
  if (logo) out.logo = logo;
  // the game's own pictures (IGDB's, SteamGridDB's, Steam's screenshots, else its artworks): never a release's, nor a
  // download site's banner the enrichment mixed in (« Undertale Pre-Installed », « … Reviews » of ankergames.net)
  const shots = pictures(e.screenshots, x?.screenshots, e.artworks);
  if (shots.length) out.shots = shots;
  // the description by the rule, as the sheet shows it without Steam's: the first source's text in the language asked (IGDB's
  // summary is English), well written, its slogan and headings left out — never a release's notes as the game's summary, nor
  // a text in another script (« 2 Fights in 2 Tight Spaces » had a Russian one)
  const texts = [e.summary, e.description, x?.description].map((t) => String(t || '').trim()).filter((t) => t && !releaseText(t) && latinText(t));
  const about = aboutShown('', false, texts, lang === 'fr');
  if (about) out.about = about;
  // nothing in French: the English one apart, for a store that says « En anglais » beside it
  const english = !about && lang === 'fr' ? aboutShown('', false, texts, false) : '';
  if (english) out.about_en = english;
  if (x?.adult === true) out.adult = true;
  return out;
}

// ---- THE Steam game of a row ---------------------------------------------------------------------------------------
/** The Steam game of a catalogue row, decided ONCE for every door of the console's store — the Catalogue's sheet, its tiles
 * and carousel, the state « already on the console », and the merged store (nova.stores): never one number in one place
 * and another elsewhere (« HITMAN 3: The Disruptor Pack / HITMAN World of Assassination » had no Steam number in nova.stores
 * and Steam's World of Assassination on its sheet; Black Ops 6 kept 2933620, which Steam's page now calls « Call of Duty® »).
 *
 * - A package of games or of a game's content (a pack, a collection, two names joined by « / »: storeSourceFacts.packageTitle)
 *   is never one game of Steam's: none (an add-on keeps its own number).
 * - An edition named after its soundtrack borrows its game's number (`steam_game`).
 * - Otherwise the row's number, as Steam's store tells it TODAY when it has been asked (the backend's steam_live_number: the
 *   page of the number answers with a name of the same game, else Steam's search gives the number of exactly that name,
 *   else none) — with the name Steam writes and its store genres in Steam's language.
 * Nothing here imports React or the plugin: a screen hands in its call (askSteamLive). */
const steamId = (v: unknown) => { const n = Number(v); return Number.isSafeInteger(n) && n > 0 && n < 0x80000000 ? n : 0; };

/** What Steam's store said of a row's number: the game's number today (0: Steam has no such game), its name, its genres. */
export type SteamLive = { app: number; name: string; genres: string[]; /** Steam's name is the row's, or one its releases give */ own?: true };

const told = new Map<string, SteamLive>();
const keyOf = (a: Asked) => `${a[0]}|${a[1].trim().toLowerCase()}|${a[2] || ''}`;
/** What Steam's store is asked of a row: its number and its title; a PC game without a number (« Ninja Gaiden Sigma », known by
 *  IGDB alone) its title and its year, so that an older game never takes its remake's number. Null: nothing to ask. */
type Asked = [number, string, number?];
function askOf(x: any): Asked | null {
  const own = askedNumber(x), title = String(x?.title || '').slice(0, 200);
  if (own) return [own, title];
  if (!title || (x.platform && x.platform !== 'pc') || x.platform_kind || x.identity_unreliable || (x.steam_game !== undefined && x.steam_game !== null)
    || addOn(x) || packageTitle(title) || /[+,]/.test(title) || !igdbOf(x)) return null;
  const year = namedYear(title) ?? yearOf(x);
  return year ? [0, title, year] : null;
}
/** The event sent when Steam's store has told something new (the screens draw again). */
export const STEAM_LIVE_EVENT = 'gamedeck-steam-live';

/** The row's own Steam number, before Steam's store is asked: a package none, a soundtrack's edition its game's. */
export function ownSteamNumber(x: any): number {
  return isPackage(x) ? 0 : askedNumber(x);
}
const isPackage = (x: any): boolean => !!x && typeof x === 'object' && (x.steam_game === undefined || x.steam_game === null) && packageTitle(String(x.title || '')) && !addOn(x);
/** The number Steam's store is asked about for a row: a package's too, because Steam sells some collections as one game. */
function askedNumber(x: any): number {
  if (!x || typeof x !== 'object') return 0;
  return x.steam_game !== undefined && x.steam_game !== null ? steamId(x.steam_game) : steamId(x.store_appid);
}
/** What Steam's store said of the row's number, undefined while it has not been asked (or for a row without one). A package is
 * Steam's game only under its very name: « METAL GEAR SOLID 2: Sons of Liberty - Master Collection Version » is one,
 * « Ninja Gaiden: Master Collection » is not « NINJA GAIDEN Σ [NINJA GAIDEN: Master Collection] » —, or under the name several of
 * its releases give (« HITMAN 3: The Disruptor Pack / HITMAN World of Assassination », « Metro Redux Bundle »: one bad title). */
export function steamLiveOf(x: any): SteamLive | undefined {
  const ask = x && typeof x === 'object' && told.size ? askOf(x) : null, live = ask ? told.get(keyOf(ask)) : undefined;
  return live && !live.own && isPackage(x) && plain(live.name) !== plain(x.title) ? NO_GAME : live;
}
const NO_GAME: SteamLive = { app: 0, name: '', genres: [] };
/** THE Steam number of a catalogue row, the same for every door: Steam's live number when its store has told it, else the
 * row's own (ownSteamNumber); 0 without one. */
export function steamNumberOf(x: any): number {
  const live = steamLiveOf(x);
  return live ? steamId(live.app) : ownSteamNumber(x);
}
/** Steam's name of the row's game (its own case and marks: « ELDEN RING », « Call of Duty®: Black Ops 6 »), '' before
 * Steam's store has told it or without a Steam game. */
export const steamNameOf = (x: any): string => { const l = steamLiveOf(x); return l && steamId(l.app) ? l.name : ''; };
/** Steam's store genres of the row's game in Steam's language, undefined before they are known; [] without a Steam game. */
export function steamGenresOf(x: any): string[] | undefined {
  const l = steamLiveOf(x);
  return l ? (steamId(l.app) ? l.genres : []) : undefined;
}
/** Kept what Steam's store said (the answer of `steam_live_numbers`: {"number": {app, name, genres}}) for the rows asked. */
export function rememberSteamLive(rows: any[], items: Record<string, any> | null | undefined): number {
  let added = 0;
  for (const x of rows) {
    const ask = askOf(x), v = ask ? items?.[ask[0] ? String(ask[0]) : ask.join('|')] : undefined;
    if (!ask || !v || typeof v !== 'object') continue;
    const app = steamId(v.app);
    const name = typeof v.name === 'string' ? v.name.trim().slice(0, 200) : '';
    const genres = Array.isArray(v.genres) ? v.genres.filter((g: unknown): g is string => typeof g === 'string' && !!g.trim()).slice(0, 6) : [];
    if (told.size >= 1024) told.clear();
    told.set(keyOf(ask), { app, name: app ? name : '', genres: app ? genres : [], ...(app && v.own === true ? { own: true as const } : {}) });
    added++;
  }
  return added;
}
/** The rows whose number Steam's store has not been asked for yet (each once per session; `most` at most, 24 for a call). */
const asked = new Set<string>();
export function rowsToAsk(rows: any[], most = 24, wants: (a: Asked) => boolean = () => true): any[] {
  const out: any[] = [], keys = new Set<string>();
  for (const x of Array.isArray(rows) ? rows : []) {
    const ask = askOf(x), k = ask && wants(ask) ? keyOf(ask) : '';
    if (!k || told.has(k) || asked.has(k) || keys.has(k)) continue;
    keys.add(k); out.push(x);
    if (out.length >= most) break;
  }
  return out;
}
/** Asks Steam's store (the backend's `steam_live_numbers`, 24 rows a call, `most` rows at most) for the rows not told yet,
 * each call within `ms`; resolves when it answered or the time is out — the rows' numbers stay their own until then. Sends
 * STEAM_LIVE_EVENT once after the first call that told something (the tiles on screen) and once at the end if more was told:
 * the screens draw again twice at most, never once per call. With `later`, a call out of time is made once more in the
 * background within `later` ms (the backend goes on reading and keeps what it read): its answer is told by the event. */
export async function askSteamLive(call: (name: string, args: any[], ms: number) => Promise<any>, rows: any[], language: string, cc = '', ms = 4000, most = 240, later = 0): Promise<void> {
  const all = (Array.isArray(rows) ? rows : []).slice(0, 400);
  const say = () => { try { (globalThis as any).dispatchEvent?.(new (globalThis as any).CustomEvent(STEAM_LIVE_EVENT)); } catch { /* no window: a bench */ } };
  let said = 0, unsaid = false, late = false;
  // the rows without a number apart: a search by name is slower than a page read, and never holds the other answers back
  const round = async (wants: (a: Asked) => boolean) => { for (let done = 0; done < most;) {
    const list = rowsToAsk(all, 24, wants);
    if (!list.length) break;
    done += list.length;
    const keys = list.map((x) => keyOf(askOf(x)!));
    for (const k of keys) asked.add(k);
    let toldNow = false;
    try {
      const r = await call('steam_live_numbers', [list.map(askOf), language, cc], ms);
      toldNow = !!(r?.ok && rememberSteamLive(list, r.items));
    } catch { late = true; /* Steam did not answer in time: the rows keep their own numbers */ }
    if (toldNow) { if (!said) { said++; say(); } else unsaid = true; }
    // what was not told (no answer, a failed reading) may be asked again later — not in this round
    const again = keys.filter((k) => !told.has(k));
    if (again.length === keys.length) { for (const k of again) asked.delete(k); break; }
    setTimeout(() => { for (const k of again) if (!told.has(k)) asked.delete(k); }, 0);
  } };
  await Promise.all([round((a) => a[0] > 0), round((a) => !a[0])]);
  if (unsaid) say();
  if (late && later > 0) void askSteamLive(call, all, language, cc, later, most);
}
/** Whether a picture is of another game of Steam's than `app`: its address names that game's number. */
export function otherAppPicture(url: unknown, app: number): boolean {
  const m = /\/apps\/(\d+)\//.exec(typeof url === 'string' ? url : '');
  return !!m && app > 0 && Number(m[1]) !== app;
}
/** The pictures the releases of a row give of it (IGDB's, SteamGridDB's): the store card's own (`package_artwork`, the
 *  backend's), else the ones most of them give; undefined when they have none, or when the player chose the row's. */
export function releasesArtwork(x: any): Record<string, string> | undefined {
  if (x.package_artwork && typeof x.package_artwork === 'object') return x.package_artwork;
  if (Array.isArray(x.artwork_manual) && x.artwork_manual.length) return undefined;
  const out: Record<string, string> = {};
  for (const kind of ['cover', 'hero', 'header', 'logo']) {
    const count = new Map<string, number>();
    for (const s of releasesOf(x)) { const u = gamePicture(s.artwork?.[kind]); if (u && !/\/apps\/\d+\//.test(u)) count.set(u, (count.get(u) || 0) + 1); }
    const best = [...count].sort((a, b) => b[1] - a[1])[0];
    if (best) out[kind] = best[0];
  }
  return Object.keys(out).length ? out : undefined;
}
/** The pictures of a row at every door: a package that is no game of Steam's shows its own, never those of the one game whose
 *  number its releases carry; the row's otherwise. */
export function shownArtwork(x: any): any {
  const art = isPackage(x) && !steamNumberOf(x) ? releasesArtwork(x) || x.artwork : x?.artwork, cover = releasesCover(x, art);
  return cover ? { ...art, cover } : art;
}
/** The upright cover the releases of a row give of it, when the row's own is on a download site's page (« Mario Kart World »,
 *  « Paper Mario ») or missing; undefined when its own stands. */
export function releasesCover(x: any, art: any = x?.artwork): string | undefined {
  if (!x || typeof x !== 'object' || gamePicture(art?.cover) || !releasesOf(x).length) return undefined;
  return gamePicture(releasesArtwork(x)?.cover);
}
/** Forgets everything Steam's store said (tests). */
export function forgetSteamLive(): void { told.clear(); asked.clear(); }
/** The row as every door shows it: its `store_appid` THE number (steamNumberOf); when that is not the row's own number, what
 * the row kept from Steam's page of its old number (an enrichment of that page, its `steam_*` facts) is left out — those are
 * another game's (Black Ops 6's 2933620 is Steam's « Call of Duty® »; World of Assassination is not the Disruptor Pack). */
export function withSteamNumber<T>(x: T): T {
  if (!x || typeof x !== 'object') return x;
  const row: any = x, app = steamNumberOf(row), own = steamId(row.store_appid);
  if (app === own) return x;
  const out: any = { ...row, store_appid: app || null };
  if (!app) out.artwork = shownArtwork(row);
  else if (own && row.artwork && typeof row.artwork === 'object') out.artwork = { ...releasesArtwork(row), ...Object.fromEntries(Object.entries(row.artwork).filter(([, u]) => u && !otherAppPicture(u, app))) };
  for (const k of Object.keys(out)) if (k.startsWith('steam_') && k !== 'steam_appid' && k !== 'steam_game') delete out[k];
  const en = row.enrichment;
  if (en && typeof en === 'object') {
    if (String(en.metadata_source || '').toLowerCase() === 'steam' || (own && steamId(en.store_appid) === own)) delete out.enrichment;
    else out.enrichment = Object.fromEntries(Object.entries(en).filter(([k]) => !k.startsWith('steam_') && k !== 'store_appid'));
  }
  return out;
}

// ---- a tile's words ---------------------------------------------------------------------------------------------------
/** A game's words on a tile and on the carousel — the sheet's: Steam's name of the game when its store told it (its case:
 * « ELDEN RING », never capitals Steam does not write), else the catalogue's title closed; Steam's store genres for a game on
 * Steam (none until they came, the shared module's rule), else the source's by the shared table. */

/** A name as another shop is asked for it: without its ® ™ © (ROMDeck finds nothing for « Call of Duty®: Black Ops 6 »). */
export const unmarked = (title: unknown): string => String(title || '').replace(/[™®©]/g, '').replace(/\s+/g, ' ').trim();
/** The names a game goes by, for another shop's search, none with its marks: Steam's, its own, then those its releases give, the most given first (« Hitman 3 »
 *  is « HITMAN World of Assassination » on Steam and « Hitman 3 » on a console) — never a package's; three at most. */
export function workNames(x: any): string[] {
  const count = new Map<string, { name: string; n: number }>();
  for (const s of releasesOf(x)) {
    const name = closedTitle(String(s.identity_title || s.title || '')).replace(NAMED_YEAR, '$1'), k = bareTitle(name);
    if (!k || packageTitle(name) || /[+,([]/.test(name)) continue;
    const c = count.get(k); if (c) c.n++; else count.set(k, { name, n: 1 });
  }
  const given = [...count.values()].filter((c) => c.n > 1).sort((a, b) => b.n - a.n).map((c) => c.name);
  const own = [steamNameOf(x), x?.title, x?.display_title].map((t) => unmarked(unsold(t).replace(NAMED_YEAR, '$1'))).filter((t) => t && !packageTitle(t));
  const out: string[] = [];
  for (const t of [...own, ...given.map(unmarked)]) if (t && !out.some((o) => bareTitle(o) === bareTitle(t))) out.push(t);
  return (out.length ? out : [unmarked(x?.title)].filter(Boolean)).slice(0, 3);
}
/** Whether two rows of the Catalogue are one game (their Steam numbers as Steam tells them today): the same number; else the
 *  same name out the same year, when no number of either says otherwise (« Grand Theft Auto (GTA) » and « Grand Theft Auto »,
 *  1997). An older game and its remake never are, nor a console's game, an add-on, an edition, a game whose year is unknown. */
export function sameGameRow(a: any, b: any): boolean {
  const pc = (x: any) => !!x && typeof x === 'object' && !x.identity_unreliable && !x.platform_kind && (!x.platform || x.platform === 'pc') && !addOn(x)
    && (x.steam_game === undefined || x.steam_game === null);
  if (!pc(a) || !pc(b)) return false;
  const na = steamNumberOf(a), nb = steamNumberOf(b);
  if (na && nb) return na === nb && !elsewhere(a) && !elsewhere(b);
  // a row nothing identifies must be dated by its releases, not by its title alone
  const dated = (x: any, n: number, i?: string) => (n || i || yearOf(x) ? originYear(x) : undefined);
  const ia = igdbOf(a), ib = igdbOf(b), ya = dated(a, na, ia), yb = dated(b, nb, ib), name = bareTitle(rowName(a));
  return !(ia && ib && ia !== ib) && !!ya && !!yb && Math.abs(ya - yb) <= 1 && !!name && name === bareTitle(rowName(b)) && oneMore(rowName(a)) === oneMore(rowName(b));
}
/** A name that ends on a « + » (« PAC-MAN MUSEUM+ ») is another game's than the one without it. */
const oneMore = (title: string) => /\+[^\p{L}\p{N}]*$/u.test(unsold(title).replace(NAMED_YEAR, '$1'));
const rowName = (x: any) => steamNameOf(x) || closedTitle(sureTitle(x, x?.title));
/** A row named with an edition word that neither its identity's name nor Steam's has: another product under the game's number. */
const elsewhere = (x: any) => { const by = steamNameOf(x) || x.display_title; return !!by && editionBeyond(String(x.title || ''), by); };
/** The rows whose name another row has too: their Steam numbers are asked first (whether they are one game depends on it). */
export function sameNamed<T>(rows: T[]): T[] {
  const list: any[] = Array.isArray(rows) ? rows : [], count = new Map<string, number>(), names = list.map((x) => bareTitle(closedTitle(String(x?.title || ''))));
  for (const n of names) count.set(n, (count.get(n) || 0) + 1);
  return list.filter((_, i) => names[i] && count.get(names[i])! > 1).slice(0, 24);
}
/** One row per game: of the rows that are one game, the one kept is the installed one, else the one whose number is its own, then
 *  known by IGDB, then with the most versions (the sheet offers the versions of the others). Two installed both stay. The
 *  rows' own objects, in their order; the same list when nothing is said twice. */
export function oneRowPerGame<T>(rows: T[]): T[] {
  const list: any[] = Array.isArray(rows) ? rows : [];
  const groups = new Map<string, any[]>();
  for (const x of list) {
    if (!x || typeof x !== 'object') continue;
    const n = steamNumberOf(x);
    for (const k of [n ? `s${n}` : '', `n${bareTitle(rowName(x))}`]) if (k.length > 1) { const g = groups.get(k); if (g) g.push(x); else groups.set(k, [x]); }
  }
  const rank = (x: any) => (x.installed ? 8 : 0) + (steamId(x.store_appid) && steamId(x.store_appid) === steamNumberOf(x) ? 4 : 0) + (igdbOf(x) ? 2 : 0);
  const versions = (x: any) => Number(x.source_count) || 0;
  const out = new Set<any>(), place = new Map<any, any>();
  for (const g of groups.values()) {
    if (g.length < 2) continue;
    for (const x of g) {
      if (out.has(x)) continue;
      const twin = g.find((y) => y !== x && !out.has(y) && !(x.installed && y.installed) && (rank(y) - rank(x) || versions(y) - versions(x) || g.indexOf(x) - g.indexOf(y)) > 0 && sameGameRow(x, y));
      if (twin) { out.add(x); if (list.indexOf(x) < list.indexOf(twin) && !place.has(twin)) place.set(twin, x); }
    }
  }
  if (!out.size) return rows;
  const first = new Map([...place].map(([kept, was]) => [was, kept])), moved = new Set(place.keys());
  return list.flatMap((x) => (first.has(x) ? [first.get(x)] : moved.has(x) || out.has(x) ? [] : [x]));
}

/** THE Steam number of a tile's game (steamNumberOf), 0 when its identity is unsure. */
export const tileSteamNumber = (g: any): number => (g?.identity_unreliable ? 0 : steamNumberOf(g));
/** The Catalogue's own name of a row, as the merged store is given it: the identity's name when most of its releases give another one
 *  (« God of War Ragnarök », not « … : Valhalla »), a game's and never a release's (gameTitle), closed and in the console's alphabet
 *  ('' otherwise); `beyond`: the row is named with an edition word its game's name has not. */
export function rowTitle(x: any): { own: string; title: string; beyond: boolean; steam: string } {
  const named = typeof x?.display_title === 'string' && x.display_title.trim() ? x.display_title : x?.title;
  const steam = !x?.identity_unreliable && (x?.steam_game === undefined || x?.steam_game === null) ? steamNameOf(x) : '';
  const own = typeof x?.title === 'string' ? gameTitle(sureTitle(x, x.title)) : '';
  const beyond = !!own && typeof named === 'string' && editionBeyond(own, steam && !editionBeyond(own, steam) ? steam : named);
  return { own, beyond, steam, title: typeof named === 'string' ? readableTitle(beyond ? own : gameTitle(sureTitle(x, named))) : '' };
}
export function tileTitle(g: any, fr: boolean): string {
  // an update's or a soundtrack's edition says its own name, with its game's genres
  const steam = g?.identity_unreliable || steamId(g?.steam_game) ? '' : steamNameOf(g);
  return unmarked(steam ? nameTypo(steam, fr) : (rowTitle(g).title || closedTitle(String(g?.title || '')) || String(g?.title || '')).replace(/(\p{L}{2}):(?=\p{Lu}\p{Ll})/gu, '$1: '));   // one name at every door, without ® nor ™
}
/** Of the rows of a list, the year that tells a game from another of the very same name (« Resident Evil 2 (2019) »), as Découvrir's
 *  tiles do (NovaHome's sameNames): only a year somebody is sure of, once Steam has told the row's number. */
export function yearsApart(rows: any[]): Map<string, number> {
  const out = new Map<string, number>(), groups = new Map<string, any[]>();
  for (const x of Array.isArray(rows) ? rows : []) {
    const k = typeof x?.id === 'string' && x.id ? `${x.platform || 'pc'}|${plain(tileTitle(x, true))}` : '';
    if (k) groups.set(k, [...(groups.get(k) || []), x]);
  }
  for (const g of groups.values()) {
    const years = g.length > 1 ? g.map((x) => (askedNumber(x) && !steamLiveOf(x) ? undefined : originYear(x))) : [];
    years.forEach((y, n) => { if (y && !namedYear(tileTitle(g[n], true)) && years.some((o, m) => m !== n && o !== y)) out.set(g[n].id, y); });
  }
  return out;
}
export function tileGenres(g: any, fr: boolean, most = 2): string[] {
  return genreWords(genresByRule(tileSteamNumber(g) > 0, steamGenresOf(g), g?.genres, fr, 6), fr).slice(0, most);
}
