/** A game installed from a file kept its Steam shortcut once uninstalled (a test import, gone from the library and still in Steam). The game sheet
 * uninstalls by the game's id; a game of the catalogue gets its shortcut rewritten by the catalogue's sync, a game with
 * no catalogue entry had nothing to remove its own. Its shortcut is removed now, when Steam still shows it as
 * GameDeck's (``cleanup`` checks the program it starts); an adopted or native Steam game is never touched. */
import { removeOwnedShortcut } from './ownedShortcutRemoval';
export type ShortcutCleanup = (ids: number[]) => Promise<any>;

/** Removes the shortcuts Steam shows as started by a GameDeck launcher (never a community launcher's, never one whose
 * details Steam does not hand over at once). */
export async function removeOwnShortcuts(ids: number[]): Promise<{ removed: number }> {
  const w: any = typeof window === 'undefined' ? null : window;
  const apps = w?.SteamClient?.Apps;
  let removed = 0;
  if (!apps?.RemoveShortcut) return { removed };
  for (const id of ids) {
    let exe = '';
    try { exe = String(w.appDetailsStore?.GetAppDetails?.(id)?.strShortcutExe || ''); } catch {}
    if (!exe.includes('/gamedeck/launchers/') || /\/gamedeck\/launchers\/community-[0-9a-f]{24}\.sh/.test(exe)) continue;
    try { await removeOwnedShortcut(apps,id); removed++; } catch {}
  }
  return { removed };
}

export async function removeLibraryShortcut(game: any, cleanup: ShortcutCleanup = removeOwnShortcuts): Promise<'removed' | 'kept' | 'none'> {
  if (!game || game.catalog_id || game.adopted_shortcut || game.adopted_external || game.steam_native_link) return 'none';
  const id = Number(game.steam_appid || 0) >>> 0;
  if (id < 0x80000000) return 'none';   // not a non-Steam shortcut's id
  try {
    const result = await cleanup([id]);
    return Number(result?.removed || 0) > 0 ? 'removed' : 'kept';
  } catch {
    return 'kept';
  }
}
