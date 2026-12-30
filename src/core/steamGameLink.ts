/** « Choisir le jeu sur Steam… »: the player names the game, picks the one meant among Steam's, and is told what it does
 * before anything is written — above all when that Steam game already is another entry of the Catalogue, because the two
 * then become one. Nothing is linked without that answer. */
import { confirmAction } from '../controllerModals';
import { confirmDestructive } from './destructiveConfirm';
import { refreshCatalogCache, safeRpc } from '../steamCatalogState';
import { syncCatalogShortcut } from '../steamCatalogSync';
import { said, tr } from './i18n';
import { chooseSteamGame, type SteamCandidate } from './steamGameChooser';

type Joins = { title?: string; versions?: number; apart?: boolean; installed?: boolean } | null;
export type LinkResult = { linked: boolean; message: string; game?: any };
const versions = (n: number) => `${n} ${n > 1 ? 'versions' : 'version'}`;

/** The question asked before linking, in the player's words: which game of the Catalogue, which game of Steam, and the
 * other entry by its name when the two would become one. */
export function linkQuestion(title: string, steamName: string, joins: Joins): { title: string; text: string; ok: string } {
  const other = String(joins?.title || '');
  if (joins && joins.apart) return { title: tr('Associer quand même ?', 'Link anyway?'), ok: tr('Associer', 'Link'),
    text: tr(`« ${other} » est déjà associé à ce jeu de Steam, et les deux sont installés : ils restent deux jeux dans le Catalogue. « ${title} » prendra le nom, la description et les images de « ${steamName} ».`,
      `“${other}” is already linked to this Steam game, and both are installed: they stay two games in the Catalog. “${title}” will take the name, the description and the pictures of “${steamName}”.`) };
  if (joins) { const n = Math.max(0, Number(joins.versions) || 0);
    return { title: tr('Réunir deux jeux du Catalogue ?', 'Join two games of the Catalog?'), ok: tr('Réunir', 'Join'),
      text: tr(`« ${other} »${n ? ` (${versions(n)})` : ''} est déjà ce jeu de Steam dans le Catalogue. « ${title} » et « ${other} » ne feront plus qu’un seul jeu, avec toutes leurs versions. Ils ne pourront plus être séparés.`,
        `“${other}”${n ? ` (${versions(n)})` : ''} already is this Steam game in the Catalog. “${title}” and “${other}” will become one game, with all their versions. They cannot be split again.`) }; }
  return { title: tr('Associer ce jeu de Steam ?', 'Link this Steam game?'), ok: tr('Associer', 'Link'),
    text: tr(`« ${title} » prendra le nom, la description, les images et les actualités de « ${steamName} » (Steam).`,
      `“${title}” will take the name, the description, the pictures and the news of “${steamName}” (Steam).`) };
}

/** Asks, then links. `steamName` is Steam's own name of the game, or its number when it was typed by hand. */
export async function linkSteamGame(g: any, app: number, steamName: string): Promise<LinkResult> {
  const before = await safeRpc('catalog_store_link_preview', g.id, app);
  if (!before?.ok) return { linked: false, message: said.error(before?.error || tr('Association impossible', 'Could not link')) };
  const ask = linkQuestion(String(g.title || ''), steamName, before.joins || null);
  // A joining cannot be undone: its question opens on « Annuler », so a second press of A on the list joins nothing
  const agreed = before.joins && !before.joins.apart ? await confirmDestructive(ask.title, ask.text, ask.ok, tr('Annuler', 'Cancel')) : await confirmAction(ask.title, ask.text, ask.ok);
  if (!agreed) return { linked: false, message: '' };
  const bound = await safeRpc('set_catalog_store_appid', g.id, app);
  if (!bound?.ok) return { linked: false, message: said.error(bound?.error || tr('Association impossible', 'Could not link')) };
  const id = String(bound.game?.id || g.id), facts = await safeRpc('enrich_catalog_store', id, app);   // the joined entry may keep the other's id
  const game = (await safeRpc('get_catalog_entry', id)) || bound.game;
  if (game?.id && game?.steam_appid) await syncCatalogShortcut(game, true, true);
  await refreshCatalogCache();
  try { window.dispatchEvent(new CustomEvent('gamedeck-catalog-changed', { detail: { id: g.id, reason: 'steam-linked' } })); } catch { /* no window */ }
  const done = tr(`Associé à « ${steamName} »`, `Linked to “${steamName}”`);
  return { linked: true, game, message: facts?.ok ? said.ok(done) : said.warn(facts?.rate_limited
    ? tr(`${done} · Steam limite les demandes, les détails viendront plus tard`, `${done} · Steam is limiting requests, the details will come later`)
    : tr(`${done} · détails de Steam pas encore reçus`, `${done} · Steam’s details not received yet`)) };
}

/** The whole path from a button: the list, the question, the link. */
export async function chooseAndLink(g: any, first?: SteamCandidate[], hint?: Element | null): Promise<LinkResult> {
  const picked = await chooseSteamGame(g, first, hint);
  return picked ? linkSteamGame(g, picked.app_id, picked.name) : { linked: false, message: '' };
}
