/** The Store owns browsing/transfers; administration and the library stay in the plugin. */
export function storeView(view: string): string {
  if (['catalog-discovery', 'catalog-alternative', 'downloads', 'operations', 'community-launchers'].includes(view)) return view;
  return /^torrent:[A-Za-z0-9:_-]{1,180}$/.test(view) ? view : 'catalog-discovery';
}


function steamId(value: unknown): number {
  if (typeof value !== 'number' && !(typeof value === 'string' && /^\d{1,10}$/.test(value))) return 0;
  const id = Number(value);
  return Number.isSafeInteger(id) && id > 0 && id <= 0xffffffff ? id : 0;
}

/** Use the verified installed-game binding, never the canonical Store AppID. */
export function installedStoreRoute(row: any, catalogue: any): string {
  const linked = row?.id && String(catalogue?.installed_game_id || '') === String(row.id);
  const id = (linked ? steamId(catalogue?.steam_appid) : 0) || steamId(row?.steam_appid);
  return id ? '/library/app/' + id : '/gamedeck';
}
