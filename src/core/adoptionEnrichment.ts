/** After « Gérer avec le Catalogue »: the details promised on the page (« détails complétés en arrière-plan »). The game's
 * Steam number, its store's facts and the external information are asked for, then the shortcut gets the pictures it is
 * missing — never another picture in place of one it has: an adopted shortcut is the player's own. Deferred off the button's
 * press: a slow source must never make the adoption feel frozen, and a failure leaves the game adopted. */
import { refreshCatalogCache, safeRpc } from '../steamCatalogState';
import { syncCatalogShortcut } from '../steamCatalogSync';

export async function enrichAdoptedGame(appId: number, seed: any, catalogId: string): Promise<void> {
  let row: any = (await safeRpc('get_catalog_by_appid', appId)) || null;
  if (!row?.id) row = seed;
  let id = String(row?.id || catalogId);
  const again = async () => { const read: any = await safeRpc('get_catalog_by_appid', appId); if (read?.id) { row = read; id = String(read.id); } };
  if (!row?.store_appid) await safeRpc('auto_match_catalog_store', id);
  await again();   // the match may have joined two entries
  if (row?.store_appid) await safeRpc('enrich_catalog_store', id, Number(row.store_appid));
  await safeRpc('enrich_catalog_external', id);
  await again();
  if (row?.id) await syncCatalogShortcut(row, true, false);
  await refreshCatalogCache();
  try { window.dispatchEvent(new CustomEvent('gamedeck-catalog-changed', { detail: { id, reason: 'adoption-enriched' } })); } catch { /* no window */ }
}
