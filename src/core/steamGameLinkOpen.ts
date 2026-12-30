/** The way to « Choisir le jeu sur Steam… » (steamGameLink, its list steamGameChooser): a chunk of its own, loaded at the press
 * instead of with Steam's start. A chunk that does not load is said, nothing is linked. */
import { said, tr } from './i18n';
import type { SteamCandidate } from './steamGameChooser';
import type { LinkResult } from './steamGameLink';

export type { LinkResult };
async function opened(run: (m: typeof import('./steamGameLink')) => Promise<LinkResult>): Promise<LinkResult> {
  let module: typeof import('./steamGameLink');
  try { module = await import('./steamGameLink'); }
  catch { return { linked: false, message: said.error(tr('La liste des jeux n’a pas pu s’ouvrir · réessayer', 'The list of games could not open · try again')) }; }
  return run(module);
}
export const chooseAndLink = (g: any, first?: SteamCandidate[], hint?: Element | null) => opened((m) => m.chooseAndLink(g, first, hint));
export const linkSteamGame = (g: any, app: number, steamName: string) => opened((m) => m.linkSteamGame(g, app, steamName));
