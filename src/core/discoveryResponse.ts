/** Defensive boundary for the optional GameSourceHub Discovery transport.
 * A malformed/partial remote response must not crash the controller Store.
 * Do not use these presentation records as trusted installation identities.
 */
import type { Card } from './storeTile';
import { projectArtwork } from './artworkRoles';
import { tr } from './i18n';
import { storeTitle } from './storeTitles';

const text = (value: unknown, max = 240): string =>
  typeof value === 'string' ? value.trim().slice(0, max) : '';
const names = (value: unknown): string[] =>
  Array.isArray(value) ? value.filter((x): x is string => typeof x === 'string')
    .map(x => text(x, 100)).filter(Boolean).slice(0, 40) : [];
const safeUrl = (value: unknown): string => {
  const url = text(value, 2048);
  return /^https:\/\/[^\s<>"']+$/i.test(url) ? url : '';
};
const positiveInteger = (value: unknown, max: number): number => {
  const n = Number(value);
  return Number.isSafeInteger(n) && n > 0 && n <= max ? n : 0;
};

const sizeIn = (raw: unknown): { min: number; max?: number; estimate?: boolean } | undefined => {
  const size = raw && typeof raw === 'object' ? raw as Record<string, unknown> : {}, min = positiveInteger(size.min, 2 ** 50), max = positiveInteger(size.max, 2 ** 50);
  return min ? { min, ...(max > min ? { max } : {}), ...(size.estimate === true ? { estimate: true } : {}) } : undefined;   // Steam's « Storage »: said « ≈ »
};
const yearIn = (item: Record<string, unknown>): number => positiveInteger(item.year, 2100) || Number(/^((?:19|20)\d\d)-\d\d/.exec(text(item.release_date, 40))?.[1] || 0);

export function discoveryCards(value: unknown): Card[] {
  if (!Array.isArray(value)) return [];
  const seen = new Set<string>();
  const result: Card[] = [];
  for (const input of value.slice(0, 500)) {
    if (!input || typeof input !== 'object' || Array.isArray(input)) continue;
    const item = input as Record<string, unknown>;
    const id = text(item.id, 180), title = text(item.title, 240);
    if (!id || !title || seen.has(id)) continue;
    seen.add(id);
    const media=projectArtwork(item);
    const shots = Array.isArray(item.screenshots) ? item.screenshots.slice(0, 30).filter(x =>
      typeof x === 'string' ? !!safeUrl(x) : !!x && typeof x === 'object' && !Array.isArray(x)) : [];
    result.push({
      id, title,
      installed: item.installed === true,
      installed_game_id: text(item.installed_game_id, 180), ...(item.files_gone === true ? { files_gone: true } : {}),
      source_count: positiveInteger(item.source_count, 100000),
      providers: names(item.providers), genres: names(item.genres),
      store_appid: positiveInteger(item.store_appid, 0x7fffffff),
      stale: item.stale === true, update_available: item.update_available === true,
      identity_unreliable: item.identity_unreliable === true,
      artwork:{cover:'',header:'',hero:'',...media.artwork},artwork_meta:media.artwork_meta,
      screenshots: shots,
      // The platform GameDeck's backend said of the card (mark_platform) and its identity, kept —
      // the merged store's « Top 50 » had Super Mario Galaxy, Breath of the Wild, Odyssey and GT3 in « pc »
      ...(/^[a-z0-9_-]{1,32}$/.test(text(item.platform, 32)) ? { platform: text(item.platform, 32) } : {}),
      ...(item.platform_kind === 'port' || item.platform_kind === 'emulator' ? { platform_kind: item.platform_kind } : {}),
      ...(text(item.identity, 120) ? { identity: text(item.identity, 120) } : {}),
      ...(item.platform_pending === true ? { platform_pending: true } : {}),
      // The revision of the background pass the card was said at, and an add-on by what its identity is
      ...(Number.isInteger(item.platform_revision) && (item.platform_revision as number) >= 0 ? { platform_revision: item.platform_revision as number } : {}),
      ...(item.add_on === true ? { add_on: true } : {}),
      // Its year (what tells an older game from its remake) and the game an update's or a soundtrack's edition is of
      ...(yearIn(item) ? { year: yearIn(item) } : {}),
      // Its size in the local catalogue (what its tile says)
      ...(sizeIn(item.size) ? { size: sizeIn(item.size) } : {}),
      ...(Number.isInteger(item.steam_game) ? { steam_game: item.steam_game as number } : {}),
    } as Card);
  }
  return result;
}

/** `sourced`: without the games no source has (what the merged store is given: every shelf, the ones built on Steam too — they are its own). */
export function discoveryShelves(value: unknown, sourced = false): { title: string; items: Card[] }[] {
  if (!Array.isArray(value)) return [];
  return value.slice(0, 40).flatMap((raw, index) => {
    if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return [];
    const shelf = raw as Record<string, unknown>;
    const items = discoveryCards(sourced && Array.isArray(shelf.items) ? shelf.items.filter((x) => !sourceless(x)) : shelf.items);
    if (!items.length) return [];
    return [{ title: storeTitle(text(shelf.title, 120)) || tr(`Sélection ${index + 1}`,`Selection ${index + 1}`), items }];   // GameSourceHub's French titles in English when Steam is
  });
}

export function discoveryFacets(value: unknown): string[] { return names(value); }

/** A shelf or a list built on Steam's store (« Pic de joueurs Steam sur 24 h », « Meilleures ventes Steam », « À venir — listes de
 *  souhaits Steam »): Découvrir's to show, never the Catalogue's, which says its sources only. */
export const steamBuilt = (x: unknown): boolean => {
  const o = x && typeof x === 'object' ? x as Record<string, unknown> : {};
  return [o.title, o.name, o.label, o.id].some((v) => typeof v === 'string' && /(^|[^a-z])steam([^a-z]|$)/i.test(v));
};
/** A game the online catalogue knows without any source of GameDeck (a Steam card, `steam:<number>`, no release): not the
 *  Catalogue's — unless the console has it, which stays said. */
const sourceless = (x: unknown): boolean => {
  if (!x || typeof x !== 'object' || Array.isArray(x)) return false;
  const o = x as Record<string, unknown>;
  if (o.installed === true || typeof o.title !== 'string') return false;
  const n = Number(o.source_count), releases = Array.isArray(o.sources) ? o.sources.length : 0;
  return ('source_count' in o && (!Number.isFinite(n) || n <= 0) && !releases) || (/^steam:/.test(String(o.id || '')) && !(n > 0) && !releases);
};
/** The answer of the online catalogue as the Catalogue shows it: its sources only. `kind`: what was asked. The lists built on Steam
 *  leave the Selection (`collections`) and the home's shelves; the games without a source leave every list of games (`items`, a
 *  shelf's); a shelf left empty goes. */
export function sourcesOnly<T>(answer: T, kind: string): T {
  if (!answer || typeof answer !== 'object' || Array.isArray(answer)) return answer;
  const a = answer as any, out: any = { ...a };
  let changed = false;
  if (Array.isArray(a.items)) {
    const kept = a.items.filter((x: unknown) => (kind === 'collections' ? !steamBuilt(x) : !sourceless(x)));
    if (kept.length !== a.items.length) { out.items = kept; changed = true; }
  }
  for (const key of ['sections', 'shelves']) {
    if (!Array.isArray(a[key])) continue;
    const kept = a[key].filter((s: any) => !steamBuilt(s)).map((s: any) => {
      const list = s && typeof s === 'object' ? (Array.isArray(s.items) ? 'items' : Array.isArray(s.games) ? 'games' : '') : '';
      if (!list) return s;
      const games = s[list].filter((x: unknown) => !sourceless(x));
      return games.length === s[list].length ? s : { ...s, [list]: games };
    }).filter((s: any) => !s || typeof s !== 'object' || !(Array.isArray(s.items) || Array.isArray(s.games)) || (s.items || s.games).length > 0);
    if (kept.length !== a[key].length || kept.some((s: any, n: number) => s !== a[key][n])) { out[key] = kept; changed = true; }
  }
  return changed ? out : answer;
}
