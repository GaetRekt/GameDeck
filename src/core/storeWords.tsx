/** How the store's lines keep to their places: a text is made shorter by whole words or whole pieces, a figure by its size (never under
 * 16 px), never cut. */
import { sentencesWithin } from './storeSourceFacts';

/** A description within `room` signs: whole sentences, else whole words and « … » — never a word cut in two. */
export function shortWords(text: string, room: number): string {
  const whole = sentencesWithin(text, room);
  return whole || `${text.slice(0, room - 1).replace(/\s+\S*$/, '').replace(/[\s,;:–—-]+$/, '')}…`;
}
/** Pieces of a line, as many as fit in `room` signs: a piece too many is left out whole, never cut. */
export function wholePieces(parts: string[], room: number, sep = ' · '): string {
  const out: string[] = [];
  for (const p of parts) if (p && (!out.length || [...out, p].join(sep).length <= room)) out.push(p);
  return out.join(sep);
}
/** The width of a letter, a figure or a space of these lines, in their size (Steam's Motiva and Fira at 500, a little wide). */
const LETTER = 0.54;
/** The size of a line that is never cut: it comes down to 16 px when a large text (« Taille du texte ») would not fit its box, whose
 * width is a container's. `more`: the room of what is beside it, in letters. */
export const fitLine = (text: string, size: string, more = 0) => `max(16px, min(${size}, calc(100cqw / ${Math.max(1, (text.length + more) * LETTER).toFixed(2)})))`;
