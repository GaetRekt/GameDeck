/** What the full-screen sheet of a game says in its scene and its cells, from its model (storeGameModel) and its verbs: pure. */
import type { SheetFact, SheetWay } from './storeSheetCells';
import { sizeRange } from './storeFactsRule';
import type { Way } from '../shared/storeOffers';
import { entryDetails } from './storeSourceFacts';
import { versionUnknown } from './catalogGameState'; import { wholePieces } from './storeWords';
import { counted, tr } from './i18n';

type Parts = { reviews: string; press: number; pressFrom: string; pad: string; deck: number; modes: string[]; runs: string; released: string; company: string; languages: string };
/** What a cell's line holds at 16 px, in letters: a piece too many is left out whole; the page says them all under the captures. */
const CELL_ROOM = 36;
/** The facts of the free cells, the surest and the most asked for first; one that is not known is not there. */
export function sheetFacts(p: Parts, genres: string[]): SheetFact[] {
  const [score, share] = p.reviews.split(/, (?=\d)/), out: SheetFact[] = [];
  const add = (id: string, label: string, value: string, detail = '') => { if (value) out.push({ id, label, value, ...(detail ? { detail } : {}) }); };
  add('reviews', tr('Avis des joueurs', 'Player reviews'), score || '', share);
  const pad = p.pad === 'full' ? tr('Manette complète', 'Full controller support') : p.pad === 'partial' ? tr('Manette partielle', 'Partial controller support') : p.deck === 3 ? tr('Bien à la manette', 'Great with a controller') : '';
  add('console', tr('Sur cette console', 'On this console'), pad || p.runs, pad ? p.runs : '');
  add('modes', tr('Modes de jeu', 'Game modes'), p.modes[0] || '', wholePieces(p.modes.slice(1), CELL_ROOM, ', '));
  add('press', tr('Presse', 'Critics'), p.press ? `${p.press}/100` : '', p.pressFrom);
  add('released', tr('Sortie', 'Released'), p.released);
  add('genres', 'Genres', wholePieces(genres.slice(0, 2), CELL_ROOM, ', '));
  add('company', tr('Studio', 'Studio'), p.company);
  return out;
}
/** The scene's two lines: what the game is, then how it is played. */
export function sheetSceneFacts(p: Parts, genres: string[], room = 84): string[] {
  return [wholePieces([...genres.slice(0, 2), p.released, p.company], room), wholePieces([...p.modes.slice(0, 2), p.languages], room)].filter(Boolean);
}
export type MainVerb = { id: string; words: unknown; verb: string; disabled?: boolean; coming?: boolean; /** the last try failed */ again?: boolean; onActivate: () => void };
/** What the sheet's own verb is among the ways to have the game (src/shared/storeOffers.ts). */
export function verbWay(v: MainVerb, o: { here?: string; running?: boolean }): Way {
  if (v.id === 'steam') return { place: 'steam', state: v.coming ? 'installing' : 'owned' };
  if (v.id === 'play') return { place: o.here === 'steam' ? 'steam' : o.here === 'shortcut' ? 'library' : 'catalog', state: 'installed' };
  return { place: 'catalog', state: v.id === 'back' ? 'unavailable' : v.id === 'transfer' || o.running ? 'installing' : 'available' };
}
/** The sheet's own verb as its first cell: where it happens, what it does, what it weighs. */
export function mainWay(v: MainVerb, o: { entry: any; here?: string; activity?: any; percent?: number; fr: boolean; waiting?: boolean }): SheetWay {
  const { entry, fr } = o, d: any = entryDetails(String(entry?.id || ''), entry || {}, fr ? 'fr' : 'en'), versions = Number(d.versions) || (o.waiting ? 0 : Number(entry?.source_count)) || 0;
  const base = { id: 'main', act: v.onActivate, off: v.disabled, icon: 'catalog' as const, place: tr('Catalogue', 'Catalog'), legend: v.id === 'install' && !v.disabled && !o.activity && !v.again ? tr('Installer', 'Install') : v.verb }, words = typeof v.words === 'string' ? v.words : '';
  const version = d.version ? tr(`Version ${d.version}`, `Version ${d.version}`) : versionUnknown(entry) ? tr('Version inconnue', 'Unknown version') : tr('Sur cette console', 'On this console');
  if (v.id === 'steam') return { ...base, icon: 'steam', place: tr('Bibliothèque Steam', 'Steam library'), verb: tr('Voir dans la bibliothèque', 'View in library'), legend: tr('Voir dans la bibliothèque', 'View in library'), detail: v.coming ? tr('Installation en cours', 'Installing now') : tr('Possédé, s’installe depuis sa page', 'Owned, installs from its page') };
  if (v.id === 'play') return { ...base, ...(o.here === 'steam' ? { icon: 'steam', place: tr('Sur la console', 'On this console') } : o.here === 'shortcut' ? { icon: 'library', place: tr('Bibliothèque', 'Library') } : {}), verb: v.disabled && words ? words : tr('Jouer', 'Play'), figure: tr('Installé', 'Installed'),
    detail: entry?.update_available && !o.here ? tr('Mise à jour disponible', 'Update available') : o.here === 'steam' ? tr('Installé par Steam', 'Installed by Steam') : version };
  if (v.id === 'repair') return { ...base, verb: words, detail: tr('Fichiers introuvables', 'Files missing') };
  if (v.id === 'back') return { ...base, verb: words, detail: tr('Ce jeu n’est plus proposé', 'This game is no longer offered') };
  if (o.activity && o.percent !== undefined && !v.disabled) return { ...base, verb: words || v.verb, figure: `${o.percent}${fr ? '\u202f' : ''}%`, detail: tr('En cours', 'Under way') };
  if (v.disabled) return { ...base, verb: words };
  return { ...base, verb: v.again ? tr('Réessayer', 'Try again') : tr('Installer', 'Install'), figure: sizeRange(d.size || entry?.size, fr) || undefined, detail: o.waiting ? tr('Recherche des versions…', 'Looking for its versions…') : versions > 0 ? counted(versions, 'version', 'versions', 'version', 'versions') : '' };
}
