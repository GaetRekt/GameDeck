import { steamLanguageLocale } from './steamLanguage';
import { frenchSpaces, tr } from './i18n';
import { typography, companyRows, sceneCompany, pressScore, reviewsShort, reviewsWords, textLanguage } from './storeFactsRule';
import * as T from '../shared/storeText';
import { closedTitle, unmarked, genreWords, latinText, mixedYears, originYear, putOnline, releasesCover, releaseText, rowModes, rowTitle, sourceCompanies, sureTitle } from './storeSourceFacts';
export { textLanguage };
/** Presentation only: never changes a catalogue identity or installation recipe. */
export function labels(raw: unknown, max = 10): string[] {
  const rows = typeof raw === 'string' ? [raw] : Array.isArray(raw) ? raw : [];
  const out: string[] = [];
  for (const row of rows.slice(0, max * 3)) {
    const value = typeof row === 'string' ? row : row?.name || row?.title || row?.label;
    if (typeof value !== 'string') continue;
    const text = value.trim().slice(0, 140);
    if (text && !out.some(v => v.toLocaleLowerCase() === text.toLocaleLowerCase())) out.push(text);
    if (out.length === max) break;
  }
  return out;
}
/** The companies of a game, each once (« FromSoftware », « FromSoftware Inc. », « FROMSOFTWARE » are one), two at most. */
export function companies(raw: unknown): string[] {
  const key = (v: string) => v.toLowerCase().replace(/[.,]/g, '').replace(/\s+(inc|ltd|llc|co|corp|corporation|gmbh|sa|sas|srl|bv|ab|oy|kk|limited)$/g, '').replace(/\s+/g, ' ').trim();
  const out: string[] = [];
  for (const v of labels(raw, 20)) if (!out.some((o) => key(o) === key(v))) out.push(v);
  return out.slice(0, 2);
}
export function mediaUrl(raw: any): string {
  const value = typeof raw === 'string' ? raw : raw?.url || raw?.src;
  if (!value) return '';   // most tiles miss a capsule, a header or a hero: `new URL('')` throws, and an exception costs ten times an address
  try { const u = new URL(value); return u.protocol === 'https:' && !u.username && !u.password ? u.href : ''; } catch { return ''; }
}
/** The hosts of a game's own pictures (the same list as storeSourceFacts.gamePicture, which a test compares): IGDB,
 * SteamGridDB, Steam's CDN. A release's page (a download site) shows its own banners and « Pre-Installed » pictures under the
 * game's name: never a screenshot of the game on its sheet. */
const GAME_PICTURE_HOSTS = /(?:^|\.)(?:images\.igdb\.com|steamgriddb\.com|steamstatic\.com|steampowered\.com|steamcdn-a\.akamaihd\.net)$/i;
/** A picture of the game itself (https, on one of those hosts), else ''. */
const shotsJudged = new Map<string, string>();
export function gameShot(raw: any): string {
  if (!raw) return '';
  // judged once per address (a page of 53 tiles parsed some 200 addresses at each drawing: 15 ms of the Selection's return)
  const key = typeof raw === 'string' ? raw : '';
  if (key) { const known = shotsJudged.get(key); if (known !== undefined) return known; }
  const v = mediaUrl(raw);
  let out = '';
  try { out = v && GAME_PICTURE_HOSTS.test(new URL(v).hostname) ? v : ''; } catch { out = ''; }
  if (key) { if (shotsJudged.size >= 2048) shotsJudged.clear(); shotsJudged.set(key, out); }
  return out;
}
const MONTHS = {
  fr: ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'],
  en: ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'],
};
/** The months as Steam writes them in its dates (« 24 févr. 2022 », « 12 nov. 2012 », « Feb 24, 2022 », « 24 Feb, 2022 »). */
const MONTH_OF: [RegExp, number][] = [[/^janv?|^jan/, 0], [/^f[ée]v|^feb/, 1], [/^mar/, 2], [/^avr|^apr/, 3], [/^mai|^may/, 4], [/^juin|^jun/, 5],
  [/^juil|^jul/, 6], [/^ao[uû]|^aug/, 7], [/^sep/, 8], [/^oct/, 9], [/^nov/, 10], [/^d[ée]c|^dec/, 11]];
const monthOf = (w: string) => { const l = w.toLowerCase(); const m = MONTH_OF.find(([re]) => re.test(l)); return m ? m[1] : -1; };
/** A day from a source's or Steam's date: « 2023-03-24 », a stamp, « 24 mars 2023 », « 24 févr. 2022 », « Mar 24, 2023 »,
 * « 24 Mar, 2023 »; null for anything else (« 2023 », « Bientôt »). */
export function dayOf(raw: unknown): Date | null {
  if (typeof raw === 'number' && Number.isFinite(raw) && raw > 0) { const d = new Date(raw < 1e12 ? raw * 1000 : raw); return Number.isFinite(d.getTime()) ? new Date(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate()) : null; }
  const t = typeof raw === 'string' ? raw.trim().replace(/\s+/g, ' ') : '';
  let y = 0, m = -1, d = 0, x: RegExpExecArray | null;
  if ((x = /^(\d{4})-(\d{2})-(\d{2})/.exec(t))) { y = +x[1]; m = +x[2] - 1; d = +x[3]; }
  else if ((x = /^(\d{1,2})(?:er)? ([\p{L}]+)\.?,? (\d{4})$/u.exec(t))) { d = +x[1]; m = monthOf(x[2]); y = +x[3]; }
  else if ((x = /^([\p{L}]+)\.? (\d{1,2}),? (\d{4})$/u.exec(t))) { m = monthOf(x[1]); d = +x[2]; y = +x[3]; }
  if (m < 0 || y < 1970 || y > 2100 || d < 1 || d > 31) return null;
  const day = new Date(y, m, d);
  return day.getMonth() === m ? day : null;
}
/** A day in full, « 1er » for the first of a month, with its year — the words of NovaHome's sheet (storeDetails.dayWords). */
export function dayWords(d: Date, fr: boolean): string {
  return fr ? `${d.getDate() === 1 ? '1er' : d.getDate()} ${MONTHS.fr[d.getMonth()]} ${d.getFullYear()}` : `${MONTHS.en[d.getMonth()]} ${d.getDate()}, ${d.getFullYear()}`;
}

/** Words written in capitals that stay so in a sentence: abbreviations of games and machines. */
const KEPT_CAPITALS = /^(?:RPG|JRPG|ARPG|ACTION-RPG|FPS|TPS|RTS|MMO|MMORPG|PC|PVP|PVE|VR|IA|AI|DLC|HD|UHD|HDR|4K|8K|2D|3D|NPC|PNJ|UI|XP|OST|GOTY|USA|UK|US|UE|PS\d|CD|DVD|LAN|GPU|CPU|FPS\.)$/;
/** A paragraph written all in capitals (« DEVENEZ 007 », « LE RPG D'ACTION FANTASTIQUE ACCLAMÉ PAR LA CRITIQUE. »): none of
 * its letters in lower case, and a word of five letters at least that is no abbreviation (« RPG », « FPS » alone stay). */
export const shouted = (p: string) => !/\p{Ll}/u.test(p) && (p.match(/\p{Lu}{5,}/gu) || []).some((w) => !KEPT_CAPITALS.test(w));
/** A paragraph in sentence case (« Devenez 007 », « Le RPG d'action fantastique… »): a capital at its start and after a
 * sentence's end, the abbreviations kept (RPG, FPS, 3D…), a word with a figure kept as it is (« 007 », « 2077 »). */
export function sentenceCase(p: string): string {
  let start = true;
  return p.split(/(\s+)/).map((w) => {
    if (/^\s+$/.test(w) || !w) return w;
    const bare = w.replace(/^[«"“'(]+|[»"”')\].,;:!?…]+$/g, '');
    let out = KEPT_CAPITALS.test(bare.toUpperCase()) && bare === bare.toUpperCase() ? w : /\d/.test(w) ? w : w.toLocaleLowerCase();
    if (start) out = out.replace(/\p{L}/u, (c) => c.toLocaleUpperCase());
    start = /[.!?…]["»”)]?$/.test(w);
    return out;
  }).join('');
}
/** A description in the reader's typography, by paragraph (the rule of facts: storeFactsRule.typography). */
export function aboutWords(raw: unknown, fr: boolean): string {
  return String(raw || '').split(/\r?\n+/).map((p) => p.trim()).filter(Boolean).map((p) => typography(p, fr)).join('\n');
}
/** « Français : interface, voix » / « Pas de français » from Steam's lists of languages (its own words in the language
 * asked: « Français », « French »); '' when Steam said nothing. */
export function languageWords(listed: unknown, voiced: unknown, fr: boolean): string {
  const names = (v: unknown) => (Array.isArray(v) ? v : []).map((x) => String(x || '').trim().toLowerCase());
  const all = names(listed), audio = names(voiced);
  if (!all.length) return '';
  const mine = fr ? /^fran[cç]ais$|^french$/ : /^english$|^anglais$/;
  if (!all.some((x) => mine.test(x))) return fr ? 'Pas de français' : '';
  const voice = audio.some((x) => mine.test(x));
  return fr ? `Français : interface${voice ? ', voix' : ''}` : `English: interface${voice ? ', audio' : ''}`;
}
/** What Steam's store said of the game, as the backend gives it (`get_steam_localized_metadata`): its page in Steam's language
 * (genres, companies, date, short text, Metacritic…) and GetItems (reviews, release days, logo). Its price is Découvrir's: never read here. */
export type SteamReply = { ok?: boolean; presentation?: Record<string, any>; short_matches_english?: boolean | null };
export function storeGameModel(game: any, enriched?: any, discovery = false, language='french', steamReply?: SteamReply) {
  const extra = enriched?.enrichment || {};
  const objects = discovery ? [game, enriched, extra] : [enriched, extra, game];
  const pick = (...keys: string[]) => {
    for (const obj of objects) for (const key of keys) {
      const v = obj?.[key]; if (v != null && v !== '' && (!Array.isArray(v) || v.length)) return v;
    }
    return undefined;
  };
  const fr = steamLanguageLocale(language).startsWith('fr'), locale = steamLanguageLocale(language);
  // Steam's store, when the game is on it (the rule of facts: storeFactsRule.ts)
  const st = steamReply?.ok && steamReply.presentation && typeof steamReply.presentation === 'object' ? steamReply.presentation : null;
  const fromSteam = (key: string) => { const v = st?.[key]; return v != null && v !== '' && (!Array.isArray(v) || v.length) ? v : undefined; };
  // genres by the rule (the shared module): Steam's store's when Steam answered, else the sources' translated by ONE table
  const sourceGenreList = labels(pick('genres','genre')).filter(x => !/^(full version|pre[- ]installed game|full version pre[- ]installed game|repack)$/i.test(x));
  const genres = genreWords(st && T.steamGenres(fromSteam('genres')).length ? T.steamGenres(fromSteam('genres')) : T.genresOf(sourceGenreList, fr), fr);
  const art = Object.assign({}, ...objects.slice().reverse().map(x => x?.artwork || {}));
  const sources = Array.isArray(enriched?.sources) ? enriched.sources.slice(0, 4) : [];
  // the game's screenshots (Steam's in its order, as Découvrir's, then the catalogue's and its releases'); its artworks (key art, a logo) only when there is none
  const shotsOf = (lists: unknown[]) => lists.flatMap(x => Array.isArray(x) ? x.slice(0, 24) : []).map(gameShot).filter(Boolean);
  const captured = shotsOf([fromSteam('steam_screenshots'), pick('steam_screenshots'), pick('screenshots','gallery'), ...sources.map((x: any) => x?.screenshots)]);
  const shots = captured.length ? captured : shotsOf([extra.artworks]);
  const screenshots = [...new Set(shots)].slice(0, 24);
  // who made it: Steam's when the game is on Steam, else the source's — the first of each, each company once
  const who = sourceCompanies(pick('developers','developer'), pick('publishers','publisher'));
  const madeBy = fromSteam('developers') ?? who.developers, publishedBy = fromSteam('publishers') ?? who.publishers;
  const companyRowsOf = companyRows(madeBy, publishedBy, fr), firstCompany = sceneCompany(madeBy, publishedBy);
  // the date by the rule (the shared module's releaseOf): Steam's original release, else its day on Steam, else the
  // source's; a title naming its year — the Catalogue's or Steam's own name (« Resident Evil 4 (2005) ») — is that game
  const rel = st?.steam_release && typeof st.steam_release === 'object' ? st.steam_release : {};
  const iso = (d: Date | null) => d ? `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}` : undefined;
  const entry = { ...enriched, ...game, sources: enriched?.sources || game?.sources };
  const titled = [st?.steam_name, sureTitle(entry, game?.title), sureTitle(entry, enriched?.title)].find((t) => T.titleYear(t)) || sureTitle(entry, game?.title || enriched?.title);
  // an older game Steam began to sell later (Ninja Gaiden Sigma: 2007, on Steam in 2021) is of its own year, as in Découvrir
  const onSteam = rel.steam || (st ? iso(dayOf(fromSteam('release_date'))) : undefined);
  const from = originYear({ ...game, ...enriched }), since = Number(String(onSteam || '').slice(0, 4));
  // two games of one name, or a pack of an old console's game dated from the day it was put online: no date of the source
  const dated = pick('release_date','released','first_release_date'), sourceDate = !T.titleYear(titled) && (mixedYears(entry) || putOnline({ ...game, ...enriched }, dayOf(dated)?.getFullYear())) ? undefined : dated;
  const sourceDay = dayOf(sourceDate);
  const older = !T.titleYear(titled) && !rel.first && !!from && !!since && since - from > 1;
  const release = T.releaseOf({ original: rel.first, steam: onSteam, soon: !!(st && rel.soon),
    title: older ? `${titled} (${from})` : titled, source: iso(sourceDay), sourceYear: Number(String(sourceDate || '').trim().match(/^(?:19|20)\d\d$/)?.[0]) || undefined });
  // the qualities by the rule: Steam's categories (modes, controller), the Steam Deck's verdict, the languages with subtitles
  const steamModeKeys = T.steamModes(fromSteam('steam_player_ids'));
  // out of Steam: the source's modes by the shared module's ONE table (rowModes, the merged store's details say the same)
  const sourceModeKeys = rowModes({ game_modes: pick('game_modes','modes'), multiplayer_modes: pick('multiplayer_modes'), coop: pick('coop'), multiplayer: pick('multiplayer') }, sources);
  const sourceModes = T.modesWords(sourceModeKeys, fr);
  const modes = steamModeKeys.length ? T.modesWords(steamModeKeys, fr) : st ? [] : sourceModes;
  // « Presse »: Steam's Metacritic when Steam gives it, else IGDB's critics — never both
  const appid = Number(game?.store_appid || enriched?.store_appid || 0);
  const pressValue = pressScore(fromSteam('steam_metacritic') ?? pick('steam_metacritic'), pick('aggregated_rating'), pick('aggregated_rating_count'), appid > 0 && appid < 0x80000000, !!st || steamReply?.ok === false);   // nothing while Steam's page is awaited (never IGDB's then Steam's)
  const reviews = fromSteam('steam_reviews');
  const padKind = fromSteam('steam_controller') ?? T.steamPad(fromSteam('steam_controller_ids')) ?? pick('steam_controller');
  const deck = fromSteam('steam_deck');
  // the Steam Deck's verdict follows what Steam says of the controller; alone, it is of the whole game and has its own line (« Manette :
  // Non pris en charge sur Steam Deck » said nothing of the controller)
  const said = !!T.padWords(padKind, fr), pad = said ? T.controllerRow(padKind, deck, fr) : '', verdict = said ? '' : ({ 3: tr('Vérifié','Verified'), 2: tr('Jouable','Playable'), 1: tr('Non pris en charge','Unsupported') } as Record<number, string>)[Number(deck)] || '';
  const age = fromSteam('steam_age') ?? pick('steam_age');
  // the table of « À propos du jeu »: Découvrir's labels, in its order, a line only with its value
  const facts = [
    ...T.releaseRows(release, fr).map((r) => [r.label, r.value]),
    ...companyRowsOf,
    ['Genres', genres.join(', ')],
    [tr('Avis des joueurs','Player reviews'), reviewsWords(reviews, fr, locale)],
    [tr('Presse','Critics'), pressValue ? `${pressValue}/100` : ''],
    [tr('Modes de jeu','Game modes'), modes.join(' · ')],
    [tr('Manette','Controller'), pad],
    ['Steam Deck', verdict],
    [tr('Âge','Age rating'), age && typeof age === 'object' && /^(pegi|esrb|usk|cero)$/.test(String(age.board)) ? `${String(age.board).toUpperCase()} ${String(age.value || '').slice(0, 8)}` : ''],
    [tr('Langues','Languages'), T.languagesRow(T.steamLanguage(fromSteam('steam_languages'), fr), fr) || languageWords(fromSteam('steam_supported_languages') ?? pick('steam_supported_languages'), fromSteam('steam_languages_audio') ?? pick('steam_languages_audio'), fr)],
  ].filter(([,value]) => value).map(([l, v]) => [l, fr ? frenchSpaces(String(v)) : String(v)]) as [string, string][];
  const year = release.year || 0, soon = !!release.soon;
  // the scene's lines (Découvrir's): genres · year · publisher, then the qualities (reviews, controller, modes)
  const sceneFacts = [...genres.slice(0, 3), soon ? '' : year ? String(year) : '', firstCompany].filter(Boolean).join(' · ');
  // the qualities' line by the rule (the same at every door): reviews, controller (else the Steam Deck's verdict), two modes
  const qualities = T.qualitiesLine({ reviews, pad: padKind, deck, modes: steamModeKeys.length ? steamModeKeys : st ? undefined : sourceModeKeys }, fr)
    || [reviewsShort(reviews, fr), ...sourceModes.slice(0, 2)].filter(Boolean).join(' · ');
  // every description known, for the rule: Steam's short one first, then the sources' (their language and their form judged)
  const descriptions = [...new Set(objects.flatMap((o) => ['description','summary','storyline'].map((k) => o?.[k]))
    .filter((v): v is string => typeof v === 'string' && !!v.trim()).map((v) => v.trim().slice(0, 40000)))]
    .filter((d) => !(st && typeof st.description === 'string' && d === st.description.trim()))   // Steam's long page is not its short text
    .filter((d) => !releaseText(d) && latinText(d));   // never a release's own words (the merged store's details say the same)
  // the description by the rule (the shared module's aboutShown): Steam's short text, else its long page's (when Steam wrote
  // them in the reader's language), else the sources' in that language; the reader's typography, the game's own name
  const english = fr && steamReply?.short_matches_english === true;
  const steamLong = st && !(fr && (steamReply as any)?.description_matches_english === true) && typeof st.description === 'string' ? st.description : undefined;
  // Steam's short text as Découvrir reads it (GetItems: `steam_short`, which Steam may not have — Metro 2033's sheet then says
  // its long page's, as Découvrir's does), else its page's short text when GetItems did not answer
  const short = st && typeof st.steam_short === 'string' ? (st.steam_short.trim() || undefined) : fromSteam('short_description');
  const about = T.aboutShown({ steam: english && short === fromSteam('short_description') ? undefined : short, steamLong, sources: descriptions,
    title: st?.steam_name || game?.title || enriched?.title }, fr);
  // no text in French, once Steam has answered: the game's English one, which the sheet says is in English — Steam's, else a source's
  const inEnglish = fr && !about && (steamReply?.ok !== undefined || !(appid > 0)) ? T.aboutShown({ steam: short, steamLong: st?.description, sources: descriptions, title: st?.steam_name || game?.title || enriched?.title }, false) : '';
  // the logos to try: Steam's (GetItems, then its old fixed path), then the source's
  const logos = [...new Set([mediaUrl(fromSteam('steam_logo')), steamLogoUrl(game?.store_appid || enriched?.store_appid), gameShot(art.logo)].filter(Boolean))];
  // the game's name as Steam writes it when its store answered (« ELDEN RING »), without its ® nor ™, the tiles' too
  return {title:unmarked((st?.steam_name && !game?.steam_game ? T.nameTypo(st.steam_name, fr) : '') || (game?.catalog_id ? '' : rowTitle(entry).title) || closedTitle(String(game?.title || enriched?.title || ''))) || tr('Jeu','Game'),genres,cover:gameShot(art.cover) || objects.map(x => releasesCover(x)).find(Boolean) || gameShot(art.header),
    hero:gameShot(art.hero) || gameShot(art.background) || gameShot(art.header),steamHero:gameShot(fromSteam('steam_hero')),screenshots,facts,sceneFacts,qualities,
    // what the cells and the lines of the full-screen sheet say (core/storeSheetWords), each a fact on its own
    parts:{reviews:reviewsWords(reviews, fr, locale),press:pressValue,pressFrom:pressValue?(fromSteam('steam_metacritic')||pick('steam_metacritic')?'Metacritic':'IGDB'):'',pad:padKind==='full'||padKind==='partial'?padKind as string:'',deck:Number(deck)||0,modes,
      runs:st?.steam_runs==='linux'?tr('Linux natif','Native Linux'):st?.steam_runs==='proton'||st?.steam_platforms?.windows===true?'Windows · Proton':'',released:T.releaseRows(release, fr)[0]?.value||'',company:firstCompany,
      languages:T.languagesRow(T.steamLanguage(fromSteam('steam_languages'), fr), fr)},
    onSteam: !!st, logos, reviewsLine: reviewsShort(reviews, fr),
    description: about, descriptions, about, steamLong, inEnglish, steamEnglish: inEnglish ? st?.description : undefined,
    provenance:String(pick('metadataSource') || '').slice(0, 80),uncertain:!!(game?.identity_unreliable || enriched?.identity_unreliable)};
}
/** Steam's own logo of a game at its old fixed path (« logo.png »), '' without a Steam number. */
export function steamLogoUrl(appid: unknown): string {
  const id = Number(appid);
  return Number.isSafeInteger(id) && id > 0 && id < 0x80000000 ? `https://steamcdn-a.akamaihd.net/steam/apps/${id}/logo.png` : '';
}
