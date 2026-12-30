import { tr } from './i18n';

/** A game whose files are gone from the console (filesGone) leaves the library: asked first, nothing is deleted, and the backend looks
 * for the files again before (a folder that is back, a drive unplugged: the game stays). `null`: the player kept it. */
export async function forgetGone(gameId: unknown, title: unknown, call: (name: string, args: any[], label: string, ms: number) => Promise<any>,
  ask: (title: string, text: string, ok: string) => Promise<boolean>): Promise<{ ok: boolean; text: string } | null> {
  const words = tr('Retirer de la liste', 'Remove from the list');
  if (!await ask(words, tr(`Les fichiers de « ${title} » ne sont plus sur la console. Le jeu sera de nouveau à installer ; rien n’est supprimé.`, `The files of “${title}” are no longer on the console. The game will be there to install again; nothing is deleted.`), tr('Retirer', 'Remove'))) return null;
  const r = await call('forget_missing_game', [String(gameId || '')], words, 30000);
  return r?.ok ? { ok: true, text: tr('Retiré de la liste des jeux installés', 'Removed from the installed games') } : { ok: false, text: String(r?.error || tr('Échec', 'Failed')) };
}
/** « Réinstaller »: the old record leaves first, so that the new copy is the only one. '' : go on, else why not. */
export async function clearGone(gameId: unknown, call: (name: string, args: any[], label: string, ms: number) => Promise<any>): Promise<string> {
  const r = await call('forget_missing_game', [String(gameId || '')], tr('Réinstaller', 'Reinstall'), 30000);
  return r?.ok ? '' : String(r?.error || tr('Échec', 'Failed'));
}
/** The Steam shortcut, the collections and the lists follow; the game's page read again, null when it is not one of the catalogue. */
export async function followForgotten(id: unknown, call: (name: string, args: any[], label: string, ms: number) => Promise<any>,
  ctx: { syncCatalogShortcut?: (entry: any, force?: boolean) => Promise<any>; refreshCatalogCache?: () => any; refresh?: () => any }): Promise<any> {
  const fresh = id ? await call('get_catalog_entry', [id], tr('Fiche du jeu', 'Game details'), 15000).catch(() => null) : null;
  if (fresh?.id) await Promise.resolve(ctx.syncCatalogShortcut?.(fresh, true)).catch(() => null);
  await Promise.resolve(ctx.refreshCatalogCache?.()).catch(() => null); await Promise.resolve(ctx.refresh?.()).catch(() => null);
  try { window.dispatchEvent(new CustomEvent('gamedeck-catalog-changed', { detail: { id: String(id || ''), reason: 'uninstalled' } })); } catch { /* no window */ }
  return fresh?.id ? fresh : null;
}
