/** What the Selection's scene says of the game in focus: at once what its tile knows, then — once the player stayed on it a quarter
 * of a second — what its sheet knows (its entry of the local catalogue, Steam's page of it), kept in memory for the session.
 * The words are the sheet's own (storeGameModel): one name, one description, one price at every door. */
import type { Card } from './storeTile';
import { gameWays } from './gameWays';
import { onItsWay, sceneWays } from '../shared/storeOffers';
import { loadLocalizedSheet, localizedDisplayCard, readAhead } from './localizedSheetMetadata';
import { readStoreCountry } from './steamLanguage';
import { sizeRange } from './storeFactsRule';
import { storeGameModel } from './storeGameModel';
import { rememberSteamLive, steamLiveOf, STEAM_LIVE_EVENT, entryDetails, originYear, tileGenres, tileSteamNumber, tileTitle, withSteamNumber } from './storeSourceFacts';
import { takeTileQuota } from './storeTilesLive';
import { tr } from './i18n';

export const STAGE_WAIT_MS = 250;
/** The game of the scene: its tile, and what the console has of it. */
export type StageGame = { key: string; card: Card; here: boolean; installing?: number };
type Call = (name: string, args: any[], ms: number) => Promise<any>;
/** `old`: the console's state of the game may have changed since; its words stay until it is read again. */
export type StageFacts = { entry?: any; steam?: any; /** when Steam had no answer: asked again a minute later */ silent?: number; old?: boolean };
const known = new Map<string, StageFacts>();
export const stageFactsKnown = (id: string): StageFacts => known.get(id) || {};
/** A game installed, updated or removed (all of them without a number): asked again the next time the scene shows it. */
export function forgetStageFacts(id = ''): void { for (const [key, have] of known) if (!id || key === id || have.entry?.id === id) known.set(key, { ...have, old: true }); }
/** The name Steam gives the scene is the tile's too: told once to the tiles when nobody had asked it yet. */
function nameTold(card: Card, app: number, steam: any): void {
  const name = steam?.ok ? steam.presentation?.steam_name : '';
  if (!name || steamLiveOf(card) || !rememberSteamLive([card], { [app]: { app, name, genres: steam.presentation.genres } })) return;
  try { globalThis.dispatchEvent?.(new CustomEvent(STEAM_LIVE_EVENT)); } catch { /* no window: a bench */ }
}
const steamPage = (app: number, french: boolean, call: Call) => readStoreCountry().then((cc) => loadLocalizedSheet(app, french ? 'french' : 'english', (name, ...args) => call(name, args, 15000), cc));
/** The page of results has no scene: once the player stayed on a tile, Steam's page of it is read, so that its sheet opens on its words. */
export function readSheetAhead(card: Card, french: boolean, call: Call): ReturnType<typeof setTimeout> {
  return setTimeout(() => { const app = tileSteamNumber(card);
    if (app && takeTileQuota(1)) void readAhead(() => steamPage(app, french, call)); }, 2 * STAGE_WAIT_MS);
}
/** Reads what the tile does not know. `told` once per answer (the entry, Steam's page); a game already read asks nothing. */
export async function readStageFacts(card: Card, french: boolean, call: Call, told: () => void): Promise<void> {
  const id = String(card.id || ''), have = known.get(id), read = have?.steam || (have?.steam === null && Date.now() - (have.silent || 0) < 60000);
  if (!id || (!have?.old && have?.entry !== undefined && read)) return;
  const keep = (part: StageFacts) => { if (known.size >= 96) known.delete(known.keys().next().value!); known.set(id, { ...known.get(id), ...part }); told(); };
  if (have?.old) known.set(id, { ...have, old: false });   // asked once, whoever else shows it meanwhile
  const app = tileSteamNumber(card);
  await Promise.all([
    have?.entry !== undefined && !have.old ? null : (/^gd-/.test(id) ? call('get_catalog_entry', [id], 15000) : call('resolve_gsh_discovery_entry', [id, card.store_appid, card.title], 15000))
      .then((entry) => keep({ entry: entry?.id ? entry : null }), () => keep({ entry: known.get(id)?.entry ?? null, old: true })),   // no answer: what is known is said, and it is asked again
    read || !app || !takeTileQuota(1) ? null : readAhead(() => steamPage(app, french, call))
      .then((steam) => { if (steam) { nameTold(card, app, steam); keep({ steam: steam.ok ? steam : null, silent: Date.now() }); } }),
  ]);
}

/** One way to have the game, in the scene: its place, its figure (a size, a state). */
export type StageOffer = { id: string; place: string; figure: string; accent?: boolean };
export type StageLines = { title: string; art: any; appid: number; logos: string[]; shots: unknown[]; facts: string[]; about: string; offers: StageOffer[] };

/** Two ways at most, in the store's order (gameWays): what X does first, then the other one. Never Steam's price nor its offer: the
 * Catalogue says its sources, and what the player has by Steam (installed, on its way, owned). */
export function stageOffers(game: StageGame, entry: any, _model: unknown, fr: boolean): StageOffer[] {
  const { card } = game, place = tr('Catalogue', 'Catalog');
  const details: any = entry ? entryDetails(String(entry.id || ''), entry, fr ? 'fr' : 'en') : {};
  const versions = Number(details.versions) || (/^gd-/.test(String(card.id)) || entry === null ? Number(card.source_count) : 0) || 0,   // an online card counts the sources, not the versions: said once its page is read
    size = sizeRange(details.size || card.size, fr), count = versions > 1 ? `${versions} versions` : '';
  const ways = gameWays(card, { here: game.here, installing: game.installing, entry });
  // X installs from the Catalogue: its line is there once its size or its versions are known
  if (ways[0].id === 'catalog' && ways[0].state === 'available' && !size && !count && entry === undefined) return [];
  return sceneWays(ways.filter((w) => w.state !== 'unavailable' && !(w.id === 'steam' && w.state === 'available')), (w) => w).map((w): StageOffer => {
    if (w.id === 'catalog') return w.state === 'installing' ? { id: w.id, place, figure: fr ? `Installation ${game.installing}\u202f%` : `Installing ${game.installing}%`, accent: true }
      : w.state === 'installed' || w.state === 'update' ? { id: w.id, place: details.version ? `${place} · ${details.version}` : place, figure: w.state === 'update' ? tr('Mise à jour', 'Update') : tr('Installé', 'Installed'), accent: w.state === 'update' }
        : w.gone ? { id: w.id, place, figure: tr('Fichiers introuvables', 'Files missing') }
        : { id: w.id, place: size && count ? `${place} · ${count}` : place, figure: size || count || tr('Disponible', 'Available') };
    const from = w.id === 'library' ? tr('Bibliothèque', 'Library') : w.state === 'installed' ? tr('Sur la console', 'On this console') : tr('Bibliothèque Steam', 'Steam library');
    return { id: w.id, place: from, accent: w.state === 'installing', figure: w.state === 'installing' ? onItsWay(fr).text : w.state === 'owned' ? tr('Possédé', 'Owned') : tr('Installé', 'Installed') };
  });
}
/** The words of the scene, from what is known now. */
export function stageLines(game: StageGame, facts: StageFacts, fr: boolean): StageLines {
  const { card } = game, entry = facts.entry ? withSteamNumber(facts.entry) : facts.entry, own = withSteamNumber(card), appid = tileSteamNumber(card);
  if (!facts.entry && !facts.steam) return { title: tileTitle(card, fr), art: card.artwork || {}, appid, logos: [], shots: card.screenshots || [],
    facts: [...tileGenres(card, fr, 2), String(originYear(card) || '')].filter(Boolean), about: '', offers: stageOffers(game, facts.entry, {}, fr) };
  const steam = facts.steam || undefined;
  const m = storeGameModel(localizedDisplayCard(own, steam || {}), entry ? localizedDisplayCard(entry, steam || {}) : undefined, !/^gd-/.test(card.id), fr ? 'french' : 'english', steam);
  const art = { ...card.artwork, ...entry?.artwork, ...(m.hero ? { hero: m.hero } : {}), ...(m.cover ? { cover: m.cover } : {}), ...(m.steamHero ? { steam_hero: m.steamHero } : {}) };
  const year = /(?:19|20)\d\d(?=$| ·)/.exec(m.sceneFacts)?.[0] || String(originYear(card) || '');   // the tile's rule: the year the game is from, or none
  return { title: m.title, art, appid, logos: m.logos, shots: m.screenshots, facts: [m.reviewsLine, ...m.genres.slice(0, 2), year].filter(Boolean), about: m.about, offers: stageOffers(game, entry, m, fr) };
}
/** The game the scene shows: the one in focus for STAGE_WAIT_MS (a held ◀ ▶ changes nothing on the way), told to the scene alone —
 * the page and its tiles are not drawn again. */
export type StoreStageFocus = { engaged: () => StageGame | null; dwell: (g: StageGame | null) => void; show: (g: StageGame | null) => void;
  /** the same game, whose state changed */ renew: (g: StageGame) => void; /** the focus is under the shelves, where the scene has nothing to say */ leave: () => void; away: () => boolean; listen: (f: () => void) => () => void; stop: () => void };
export function createStageFocus(wait = STAGE_WAIT_MS): StoreStageFocus {
  let now: StageGame | null = null, gone = false, timer: ReturnType<typeof setTimeout> | null = null;
  const listeners = new Set<() => void>();
  const stop = () => { if (timer) clearTimeout(timer); timer = null; };
  const tell = () => { for (const f of listeners) f(); }, back = () => { if (gone) { gone = false; tell(); } };
  const show = (g: StageGame | null) => { stop(); back(); if (g?.key === now?.key && g?.card === now?.card && g?.here === now?.here && g?.installing === now?.installing) return; now = g; tell(); };
  return { engaged: () => now, show, stop, away: () => gone, leave: () => { stop(); if (!gone) { gone = true; tell(); } },
    renew: (g) => { if (g.key === now?.key && (g.card !== now.card || g.here !== now.here || g.installing !== now.installing)) { now = g; tell(); } },
    dwell: (g) => { stop(); back(); if (g?.key === now?.key) return; timer = setTimeout(() => show(g), wait); },
    listen: (f) => { listeners.add(f); return () => { listeners.delete(f); }; } };
}
