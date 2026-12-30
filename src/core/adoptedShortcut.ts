/** Adding the Catalogue to Steam once made a second tile, without Proton, for 007 First Light,
 * a game the player had adopted, and moved its Steam link onto it. An adopted game IS the player's shortcut: its Proton,
 * prefix and pictures stay. The Catalogue keeps the shortcut Steam still knows (hidden ones too) — its link, else the one it
 * was adopted from (`adopted-steam-<app id>`) — and records it; when Steam knows neither, nothing is created nor cleared. */
import { tr } from './i18n';

/** The adopted shortcut Steam's library still has, 0 when it knows neither. */
export function adoptedShortcutOf(g: any, appId: number, store: any): number {
  const from = /^adopted-steam-(\d+)$/.exec(String(g?.installed_game_id || ''));
  for (const id of [appId, from ? Number(from[1]) : 0]) {
    if (!(id >>> 0 >= 0x80000000)) continue;
    try { if (store?.GetAppOverviewByAppID?.(id) || store?.m_mapApps?.get?.(id) || store?.m_mapApps?.get?.(id | 0)) return id >>> 0; } catch { /* not known */ }
  }
  return 0;
}

/** The shortcut an adopted game keeps (`app_id`, recorded when it changed), or `done`: what the sync answers at once. */
export async function keepAdoptedShortcut(g: any, appId: number, store: any, rpc: (name: string, ...args: any[]) => Promise<any>) {
  const adopted = adoptedShortcutOf(g, appId, store);
  if (!adopted) return { app_id: appId, done: { ok: true, skipped: true, adopted_shortcut_unavailable: true, app_id: appId } };
  if (adopted !== appId) {
    const saved = await rpc('set_catalog_steam_appid', g.id, adopted);
    if (saved?.ok === false || saved?.rpc_error) return { app_id: appId, done: { ok: false, error: saved?.error || tr('Impossible de mémoriser le raccourci Steam', 'Could not record the Steam shortcut'), app_id: adopted } };
  }
  return { app_id: adopted, done: null as any };
}
