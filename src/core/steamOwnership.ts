/** Whether the player really has a game on Steam. An answer of `GetAppOverviewByAppID` alone proves nothing: Steam knows apps
 * nobody bought (a store page seen, a demo), and any plugin may answer it. The app has to be in the library's own list, under
 * its own number, and owned or lent by the family. In doubt: not owned — nothing of the player's is then taken away. */
export function ownedInSteamLibrary(storeAppId: unknown, store: any = (globalThis as any).appStore): boolean {
  const id = Number(storeAppId);
  if (!Number.isInteger(id) || id <= 0 || id >= 0x80000000) return false;
  try {
    const app = store?.m_mapApps?.get?.(id);
    return !!app && Number(app.appid) === id && (app.BIsOwned?.() === true || app.BIsBorrowed?.() === true);
  } catch { return false; }
}
/** Steam is downloading the app to this console, or has it queued (its display status: installing, verifying, updating, downloading, held). */
const COMING = new Set([3, 5, 6, 7, 18, 19, 22, 23]);
export function steamComing(appid: unknown, scope: any = globalThis): boolean {
  const id = Number(appid);
  try { const o = id > 0 && id < 0x80000000 ? scope?.appStore?.GetAppOverviewByAppID?.(id) : null; return !!o && o.installed !== true && COMING.has(Number((o.local_per_client_data || o).display_status ?? o.display_status)); } catch { return false; }
}
