/** The cover of a game the Catalogue has no picture of: the one the online catalogue has for a game of exactly that name. Asked for the
 * tiles on screen, one after the other, a few a page, once a session each; two games of that name are nobody's cover. */
import { gameShot } from './storeGameModel';
import { bareTitle, gameTitle, namedYear } from './storeSourceFacts';

type Call = (name: string, args: any[], ms: number) => Promise<any>;
export const COVERS_ASKED = 8;
const covers = new Map<string, string>();
/** A game made again (« Ocarina of Time 3D », « … Remake », « Link’s Awakening DX HD ») without a cover of its own wears the first one's. */
const AGAIN = /(?:\s+(?:3d|hd|dx|remake|remaster(?:ed)?))+$/i;
/** Several games in one, or a year of its own: the name is not one game's. */
const nameOf = (title: unknown): string => { const t = String(title || ''); return /[+,|/\\]|\s&\s/.test(t) || namedYear(t) ? '' : bareTitle(gameTitle(t)); };
export const namedCover = (title: unknown): string => { const name = covers.size ? nameOf(title) : ''; return covers.get(name) || covers.get(name.replace(AGAIN, '')) || ''; };
/** The cover of the only game of that name among the online catalogue's answers. */
export function coverAmong(items: any, name: string): string {
  const same = (Array.isArray(items) ? items : []).filter((g: any) => bareTitle(g?.title) === name);
  return same.length === 1 ? gameShot(same[0].artwork?.cover) : '';
}
/** Asks for the titles not asked yet; true when a cover was found. */
export async function askNamedCovers(call: Call, titles: string[]): Promise<boolean> {
  let found = false;
  const names = new Map(titles.map((t) => [nameOf(t), gameTitle(t)]).filter(([k]) => k && !covers.has(k as string)) as [string, string][]);
  for (const [name, title] of [...names].slice(0, COVERS_ASKED)) {
    if (covers.size > 1000) covers.clear();
    covers.set(name, '');
    try {
      const r = await call('get_gsh_discovery', ['games', { search: title.replace(AGAIN, '').replace(/[‘’]/g, "'"), limit: 8, sort: 'popular' }], 8000);
      if (!r?.ok) { covers.delete(name); break; }   // no online catalogue: asked again another time
      const first = name.replace(AGAIN, ''), own = coverAmong(r.items, name), url = own || coverAmong(r.items, first);
      if (url) { covers.set(name, url); if (!own) covers.set(first, url); found = true; }   // a remake's own cover is not the first game's
    } catch { covers.delete(name); break; }
  }
  return found;
}
export function forgetNamedCovers(): void { covers.clear(); }
