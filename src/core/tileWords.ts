/** The one line under a cover of the Catalogue, the same on every page (Selection, « Tous les jeux », a search, a mood, « Tout voir », a
 * sheet's row): the game's platform and its year, « PC · 2019 », « Switch · 2023 », « PS2 · 2005 », the platform alone without a sure
 * year. Never a size: the sheet and the choice of a source say it. What the player has of the game (installed, on its way, an
 * update, owned) or that it is an add-on stands apart, at the end of the line: its words where they hold, else its mark alone.
 * Nothing here imports Steam, Decky nor React. */
import type { Line } from '../shared/storeLayout';

/** A platform (the backend's origin_platform) in Découvrir's words, whole then short (NovaHome's storeMerge and systemName: one table
 * for the two stores): « Nintendo Switch » here and « Switch » there were the same console. */
const NAMES: Record<string, [string, string?]> = {
  pc: ['PC'], atari2600: ['Atari 2600'], nes: ['NES'], snes: ['Super Nintendo', 'Super NES'], n64: ['Nintendo 64', 'N64'], gc: ['GameCube'], wii: ['Wii'], wiiu: ['Wii U'],
  switch: ['Nintendo Switch', 'Switch'], switch2: ['Nintendo Switch 2', 'Switch 2'], gb: ['Game Boy'], gbc: ['Game Boy Color', 'GB Color'], gba: ['Game Boy Advance', 'GBA'], nds: ['Nintendo DS', 'DS'], '3ds': ['Nintendo 3DS', '3DS'],
  sms: ['Master System', 'M. System'], genesis: ['Mega Drive'], saturn: ['Saturn'], dreamcast: ['Dreamcast'], pce: ['PC Engine'],
  psx: ['PlayStation'], ps2: ['PlayStation 2', 'PS2'], ps3: ['PlayStation 3', 'PS3'], ps4: ['PlayStation 4', 'PS4'], ps5: ['PlayStation 5', 'PS5'], psp: ['PlayStation Portable', 'PSP'], psvita: ['PlayStation Vita', 'PS Vita'],
  xbox: ['Xbox'], xbox360: ['Xbox 360'], xboxone: ['Xbox One'], xboxseries: ['Xbox Series'], arcade: ['Arcade'],
};
const ALIAS: Record<string, string> = { gamecube: 'gc', ngc: 'gc', ds: 'nds', n3ds: '3ds', ps1: 'psx', vita: 'psvita', megadrive: 'genesis', md: 'genesis', mastersystem: 'sms', dc: 'dreamcast', pcengine: 'pce', tg16: 'pce', mame: 'arcade' };
/** A name of more letters than this is said in its short form at once under a cover, as in Découvrir (« PSP »). */
const LONGEST = 16;
export function platformNames(platform: unknown): { name: string; short: string } {
  const said = String(platform || 'pc').toLowerCase(), id = Object.prototype.hasOwnProperty.call(ALIAS, said) ? ALIAS[said]! : said, known = Object.prototype.hasOwnProperty.call(NAMES, id) ? NAMES[id] : /^[a-z0-9]{2,12}$/.test(id) ? [id.toUpperCase()] : NAMES.pc;
  const short = known[1] || known[0]!;
  return { name: known[0]!.length <= LONGEST ? known[0]! : short, short };
}

export type Mark = 'check' | 'update' | 'coming' | 'extra' | 'gone';
/** What stands at the end of the line: its words, its mark, and what is left where the words do not hold ('' : the mark alone). */
export type TileState = { text: string; tone: Line['tone']; mark?: Mark; short: string };
export type TileWords = { name: string; short: string; year: string; state: TileState | null };
export const wordsLine = (w: TileWords, short = false): string => [short ? w.short : w.name, w.year].filter(Boolean).join(' · ');

/** In the size of the text: a letter of these lines (storeWords), a mark with its room, the room before the state. */
const LETTER = 0.54, MARK = 1.5, BETWEEN = 0.55;
/** A word's width while its font was not measured: a little wide, capitals and figures more, a space or a point less. */
const about = (text: string) => [...text].reduce((n, c) => n + (/[\s·]/.test(c) ? 0.32 : /[\dA-Z]/.test(c) ? 0.64 : 0.57), 0);
/** The line and its state as they hold in `width` px, the text `size` px: the words of the state go first, then the platform's
 *  long name, then what was left of the words: a word is never cut (`measure`: a word's width in its own size, in the page's font). The platform and the year always stand, the state too. `letters`: the room all of it takes, in letters. */
export function fitTile(w: TileWords, width: number, size: number, measure: (text: string) => number | undefined = () => undefined): { line: string; state: { text: string; mark?: Mark } | null; letters: number } {
  const s = w.state, forms: [boolean, string][] = s ? [[false, s.text], [false, s.short], [true, s.short], ...(s.short && s.mark ? [[true, ''] as [boolean, string]] : [])] : [[false, ''], [true, '']];
  const wide = (text: string) => measure(text) ?? about(text);
  let last = { line: '', state: null as { text: string; mark?: Mark } | null, letters: 0 };
  for (const [short, text] of forms) {
    const line = wordsLine(w, short), mark = s && (s.mark === 'check' || !text) ? s.mark : undefined;
    const room = wide(line) + (s ? BETWEEN + (mark ? MARK : 0) + wide(text) : 0);
    last = { line, state: s ? { text, ...(mark ? { mark } : {}) } : null, letters: room / LETTER };
    if (room * size <= width) break;
  }
  return last;
}

/** How wide a word is in the page's own font, at 500, in its size (1 = the text's px): read in the document that draws it, each once. */
let pen: { font: string; g: CanvasRenderingContext2D | null; known: Map<string, number> } = { font: '', g: null, known: new Map() };
export function holdPen(el: HTMLElement | null, font: string) {
  if (!el || !font || pen.font === font) return;
  let g: CanvasRenderingContext2D | null = null;
  try { g = el.ownerDocument.createElement('canvas').getContext('2d'); if (g) g.font = `500 100px ${font}`; } catch { g = null; }
  pen = { font, g, known: new Map() };
}
export function wordWidth(text: string): number | undefined {
  const known = pen.known.get(text);
  if (known !== undefined || !pen.g || !text) return text ? known : 0;
  const width = pen.g.measureText(text).width / 100;
  if (!(width > 0)) return undefined;
  if (pen.known.size > 600) pen.known.clear();
  pen.known.set(text, width);
  return width;
}
