/** The names of the Catalogue's collections in Steam (steamCatalogCollections.ts), and what each of them holds. */
import { isFrench } from './core/i18n';
import type { CatalogGame } from './steamCatalogState';

/** Earlier versions named every collection « [GameDeck] <name> »: the plugin's name in Steam's library. Those are
 * still GameDeck's: a standard one is taken over by its new name (its games moved, then the old one deleted). */
export const PREFIX = '[GameDeck] ';
/** A collection is named for the player, by the place its games come from and what they
 * are — « Catalogue », « Catalogue · installés »… — in Steam's language, the four side by side in Steam's alphabetical list. */
export type CollectionKey = 'all' | 'installed' | 'install' | 'updates';
/** [French, English, the earlier name after « [GameDeck] »] */
export const COLLECTION_NAMES: Record<CollectionKey, readonly [string, string, string]> = {
  all: ['Catalogue', 'Catalog', 'Catalogue'],
  installed: ['Catalogue · installés', 'Catalog · installed', 'Installés'],
  install: ['Catalogue · à installer', 'Catalog · to install', 'À installer'],
  updates: ['Catalogue · mises à jour', 'Catalog · updates', 'Mises à jour disponibles'],
};
export const collectionName = (key: CollectionKey, french = isFrench) => COLLECTION_NAMES[key][french ? 0 : 1];
/** The names a standard collection of GameDeck has: its old « [GameDeck] … » one and its name now (never the other
 * language's: a collection of that name may be the player's own). */
export const OWN_NAMES = (key: CollectionKey) => [PREFIX + COLLECTION_NAMES[key][2], collectionName(key)];
/** An old « [GameDeck] … » collection is renamed where it is, never replaced — TabMaster's
 * « Jouables » tab filtered on « [GameDeck] Installés » by its id, and a new collection broke it. Steam's own renaming: the
 * name the collection holds, then saved. False when Steam does not show the new name (a new collection is made then). */
export async function renamedInPlace(c: any, name: string): Promise<boolean> {
  if (!c || !('m_strName' in c)) return false;
  c.m_strName = name; await c.Save(); return c.displayName === name;
}
/** GameDeck's own collections are known by Steam's id for them, kept per Steam account in the frontend's storage: a
 * collection is recognised whatever its name, and renamed where it is when Steam's language changes (« Catalogue » becomes
 * « Catalog », with its games and its place in TabMaster's tabs). Without a known id, the names of OWN_NAMES are looked up. */
const IDS_KEY = 'gamedeck.collections.';
function idsKey(): string {
  try { const user = String((window as any).App?.m_CurrentUser?.strSteamID || ''); return /^\d{17}$/.test(user) ? IDS_KEY + user : ''; } catch { return ''; }
}
export function knownCollectionIds(): Partial<Record<CollectionKey, string>> {
  const key = idsKey(); if (!key) return {};
  try { const v = JSON.parse(globalThis.localStorage?.getItem(key) || '{}'); return v && typeof v === 'object' && !Array.isArray(v) ? v : {}; } catch { return {}; }
}
export function keepCollectionIds(ids: Partial<Record<CollectionKey, string>>) {
  const key = idsKey(); if (!key) return;
  try { globalThis.localStorage?.setItem(key, JSON.stringify(ids)); } catch { /* storage refused: the names are looked up next time */ }
}
/** The collection of GameDeck for `key`, under its name now (renamed where it is when needed), undefined when there is none
 * yet. The collection known by its id is GameDeck's whatever its name; once one is known, a collection that only bears the
 * same name is never taken for it (it may be the player's own). Without a known id: the collection under its name now, or
 * the old « [GameDeck] … » one renamed. Every other collection of GameDeck found for `key` goes into `retired`. */
export async function ownCollection(cs: any, key: CollectionKey, marks: Partial<Record<CollectionKey, string>>, retired: any[]) {
  const tag = collectionName(key);
  const marked = marks[key] ? cs.GetCollection?.(marks[key]) : undefined;
  const byName = (n: string) => { const id = cs.GetCollectionIDByUserTag?.(n); return id ? cs.GetCollection?.(id) : undefined; };
  const own = marked ? [byName(OWN_NAMES(key)[0]), undefined] : OWN_NAMES(key).map(byName);
  let c = marked && (marked.displayName === tag || await renamedInPlace(marked, tag)) ? marked : undefined;
  if (!c && !marked) c = own[1] || (await renamedInPlace(own[0], tag) ? own[0] : undefined);
  for (const other of new Set([marked, ...own])) if (other && other !== c) retired.push(other);
  if (marked && marked !== c) delete marks[key];
  return c;
}
/** « Installed » on Steam's side: the catalogue says installed and the library did not find its files missing. A game whose drive
 * is unplugged stays installed: it was put on « à installer » and out of sight until the drive came back. */
export const installedHere = (g: CatalogGame) => !!g.installed && ((g as any).install_present !== false || (g as any).installation_state === 'offline');
/** A standalone client (OpenRA, Odamex, CnCNet…) is no catalogue entry, but its shortcut is the game itself, installed:
 * it belongs with the installed games too. Its shortcut ids, as rows. */
export const standaloneRows = (ids: readonly number[] = []): CatalogGame[] => Array.from(new Set(ids.map((n) => Number(n) >>> 0)))
  .filter((n) => n >= 0x80000000).slice(0, 64).map((n) => ({ id: `standalone:${n}`, title: '', steam_appid: n, installed: true } as any));
/** The shortcuts Steam hides now (« Cachés »), the Catalogue's own of games to install among them (steamPlaceholderHide). */
export function hiddenInSteam(): Set<number> {
  try { return new Set((globalThis as any).collectionStore.GetCollection('hidden').allApps.map((a: any) => Number(a.appid) >>> 0)); } catch { return new Set(); }
}
/** What each collection holds. « Catalogue » holds what « Catalogue · installés » does, the standalone clients too: it said 11 games
 * beside 13 installed. Steam counts only what it shows, so the games to install it hides are not put on their shelf. */
export function collectionSpecs(rows: CatalogGame[], standalone: readonly number[] = [], hidden: ReadonlySet<number> = hiddenInSteam()): [CollectionKey, CatalogGame[]][] {
  const clients = standaloneRows(standalone), here = rows.filter(installedHere);
  return [
    ['all', [...rows, ...clients]],
    ['installed', [...here, ...clients]],
    // Steam-like shelves: games in the library but not downloaded, and pending updates.
    ['install', rows.filter((g) => !installedHere(g) && g.steam_appid && !hidden.has(Number(g.steam_appid) >>> 0))],
    ['updates', here.filter((g) => g.update_available)],
  ];
}
