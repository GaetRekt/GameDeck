import { confirmedGameUpdate } from './confirmedGameUpdate';
import { emptyReleaseList, releaseListError, withReleaseContext } from './releaseListContext';
import { tr } from './i18n';

/** An installed game brought to a version the player picks in its list, whatever its own is — known, unknown, newer. Nothing starts
 * by itself: the list, then what the backend asks to be confirmed (another source, a version it cannot compare, one it does not
 * know). `null`: given up. */
export async function updateByHand(entry: any, call: (method: string, args: any[], label: string, timeout: number) => Promise<any>, confirm: (title: string, text: string, label: string) => Promise<boolean>,
  start?: () => void): Promise<{ ok: boolean; error?: string; queued?: boolean; job_id?: string } | null> {
  const id = String(entry?.id || ''), live = await call('get_catalog_release_choices', [id], tr('Versions publiées', 'Published versions'), 45000).catch(() => null);
  if (releaseListError(live)) return { ok: false, error: releaseListError(live) };
  const rows = (live?.ok && Array.isArray(live.items) ? live.items : Array.isArray(entry?.sources) ? entry.sources : []).filter((s: any) => String(s?.kind || '').toLowerCase() !== 'metadata' && !!String(s?.id || '').trim());
  if (!rows.length) return { ok: false, error: emptyReleaseList(live, tr('Aucune version installable dans les sources actuelles', 'No installable version in the current sources')) };
  const offered = rows.findIndex((s: any) => String(s.provider || '') === String(entry.update_provider || '') && String(s.id) === String(entry.update_source_id || ''));
  const dialogs = await import('../steamLike');   // the heavy dialog, only when a version is to be picked
  const choice = await dialogs.openUpdateReleaseDialog(String(entry.title || ''), rows, Math.max(0, offered), Number(entry.store_appid || 0), String(entry.installed_version || ''), undefined, entry);
  if (!choice) { const why = dialogs.takeInstallDialogError(); return why ? { ok: false, error: why } : null; }
  const picked = choice.source || rows[Math.min(Number(choice.sourceIndex || 0), rows.length - 1)], options = withReleaseContext(choice.variantId ? { variant_id: String(choice.variantId) } : {}, picked, choice.downloadOnly);
  start?.();
  const r = await confirmedGameUpdate((o) => call('update_catalog', [id, String(picked.provider || ''), String(picked.id || ''), o], tr('Mise à jour', 'Updating'), 1800000), options, confirm);
  if (r?.cancelled) return null;
  return r?.ok ? r : { ok: false, error: String(r?.error || tr('Mise à jour impossible', 'Update failed')) };
}
