/** Where the console has a game of the Catalogue already, whatever installed it — the same state and the same A as
 * Découvrir's for the same game, whatever the door (NovaHome's storeMerge.hereOf / markHere):
 * - installed by the Catalogue → « Jouer » (the sheet's own entry, catalogSheetVerbs);
 * - installed by Steam (Steam's library says `installed`) → « Sur la console · Installé par Steam » and « Jouer », Steam's
 *   start of its app (Metro 2033 offered « Installer avec le Catalogue » while Steam had installed it);
 * - a shortcut of Steam's library of exactly its name whose program is a PC game's (installed by hand, by another
 *   launcher, adopted by GameDeck) → « Bibliothèque · Installé » and « Jouer », that shortcut's start (Cyberpunk 2077);
 * - owned on Steam and not installed → « Installer avec Steam »; else the choice of source.
 * Nothing here imports Steam nor the plugin: the screens hand in their readers (screenCtx.hereReaders). */
import { useEffect, useState } from 'react';
import { steamNameOf, steamNumberOf } from './storeSourceFacts';

/** Who has the game on the console besides the Catalogue's own entry, and the library's app that starts it. */
export type Here = { by: 'steam' | 'shortcut'; app: number };
type Shortcut = { appid: number; name: string; exe?: string };
/** What the screens hand in: Steam's library shortcuts, the program of one, and the match of an entry against them
 * (storeSource.shortcutsHere, the rule nova.stores follows for the same games). */
export type HereReaders = {
  shortcuts: () => Shortcut[];
  exeOf?: (appid: number) => Promise<string>;
  match: (rows: any[], list: Shortcut[], exeOf?: (appid: number) => Promise<string>) => Promise<Map<string, number>>;
};

const steamId = (v: unknown) => { const id = Number(v); return Number.isInteger(id) && id > 0 && id < 0x80000000 ? id : 0; };
/** The entry's Steam app (its store number), 0 without one or when its identity is not sure. */
export const steamAppOf = (entry: any) => (entry?.identity_unreliable ? 0 : steamNumberOf(entry));

/** Steam's own word: the app is installed on this console (its overview, on both of Steam's clients). */
export function steamInstalled(appid: unknown, scope: any = globalThis): boolean {
  const id = steamId(appid);
  if (!id) return false;
  try { return scope?.appStore?.GetAppOverviewByAppID?.(id)?.installed === true; } catch { return false; }
}

/** Where the console has the game, besides an install of the Catalogue's own (null then: its entry says so itself). */
export async function catalogHere(entry: any, readers?: HereReaders, scope: any = globalThis): Promise<Here | null> {
  if (!entry || entry.installed) return null;
  const app = steamAppOf(entry);
  if (app && steamInstalled(app, scope)) return { by: 'steam', app };
  if (!readers || typeof entry.id !== 'string' || !entry.id) return null;
  try {
    const found = await readers.match([entry], readers.shortcuts(), readers.exeOf);
    const shortcut = found.get(entry.id);
    return shortcut ? { by: 'shortcut', app: shortcut >>> 0 } : null;
  } catch { return null; }
}

/** The scene's line of the main offer for a game the console has already, Découvrir's words. */
export function hereLead(here: Here, fr: boolean): string {
  return here.by === 'steam' ? (fr ? 'Sur la console · Installé par Steam' : 'On this console · Installed by Steam') : (fr ? 'Bibliothèque · Installé' : 'Library · Installed');
}

/** The sheet's reading of where the console has its game: Steam's word at once, a shortcut's once its program is known (a
 * few hundred ms at most); read again when the game changes. */
export function useCatalogHere(entry: any, readers?: HereReaders): Here | null {
  const key = `${entry?.id || ''}|${steamAppOf(entry)}|${entry?.installed ? 1 : 0}|${String(entry?.title || '')}|${steamNameOf(entry)}`;   // Steam's name, told a moment later, may be the shortcut's
  const [here, setHere] = useState<{ key: string; here: Here | null }>({ key: '', here: null });
  useEffect(() => {
    let alive = true;
    const app = steamAppOf(entry);
    if (!entry?.installed && app && steamInstalled(app)) { setHere({ key, here: { by: 'steam', app } }); return () => { alive = false; }; }
    void catalogHere(entry, readers).then((h) => { if (alive) setHere({ key, here: h }); });
    return () => { alive = false; };
  }, [key]);
  if (here.key === key) return here.here;
  // before the reading of a new game: Steam's word, which needs no wait
  const app = steamAppOf(entry);
  return !entry?.installed && app && steamInstalled(app) ? { by: 'steam', app } : null;
}

