/** A GameDeck shortcut taken out of Steam takes its images with it. Steam's
 * RemoveShortcut leaves the custom images of the shortcut in the grid folder; on a console 16 610 removed
 * shortcuts had left 49 270 images there (9.98 GB). Every call site proved first that the shortcut is GameDeck's own
 * (its target is a GameDeck launcher, or the catalogue/library row is GameDeck's): only those images are cleared — the
 * portrait, the hero, the logo, the wide capsule and the icon (Steam's asset types 0 to 4). A Steam without the call
 * still removes the shortcut. */
export const ARTWORK_SLOTS = [0, 1, 2, 3, 4];

export async function removeOwnedShortcut(apps: any, appId: number): Promise<void> {
  if (typeof apps?.ClearCustomArtworkForApp === 'function')
    for (const slot of ARTWORK_SLOTS) { try { await Promise.resolve(apps.ClearCustomArtworkForApp(appId, slot)); } catch { /* an image that was not there */ } }
  await Promise.resolve(apps.RemoveShortcut(appId));
}
