/** Single-flight, on-demand metadata. Browsing never triggers network enrichment;
 * only opening an incomplete *local* game can request one cached IGDB/PCGW lookup.
 * Manual actions bypass this guard for user-requested repairs.
 */
let pending = false;
export function needsStoreFacts(item: any): boolean {
  const e = item?.enrichment && typeof item.enrichment === 'object' ? item.enrichment : {};
  return !(Boolean(item?.description || e.description) && Boolean((item?.genres?.length || e.genres?.length)));
}
export async function autoEnrichStoreItem(passiveRpc: any, id: string): Promise<any> {
  if (!id || pending) return null;
  pending = true;
  try { return await passiveRpc('enrich_catalog_external', [id, false], 60000); }
  finally { pending = false; }
}
