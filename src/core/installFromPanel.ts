import { said, tr } from './i18n';
import { emptyReleaseList, releaseListError, withReleaseContext } from './releaseListContext';
import { focusTransferRow } from './storeEntryFocus';

/** « Installer » from the panel's search and from its list of the Catalogue's games: the versions, the install window, the install,
 * then Steam's shortcut. `left`: the player has gone elsewhere meanwhile; `done`: what the page reads again once it is installed. */
export async function installFromPanel(fresh: any, ctx: any, { left = () => false, done }: { left?: () => boolean; done?: (updated: any) => unknown } = {}): Promise<void> {
  const { actionRpc, refresh, setMsg } = ctx, title = String(fresh.title || '');
  const live = await actionRpc('get_catalog_release_choices', [fresh.id], tr('Versions publiées', 'Published versions'), 45000);
  if (left()) return;
  if (releaseListError(live)) { setMsg(said.error(releaseListError(live))); return; }
  const sources = live?.ok && Array.isArray(live.items) ? live.items : Array.isArray(fresh.sources) ? fresh.sources : [];
  if (!sources.length) { setMsg(said.error(emptyReleaseList(live, tr('Aucune version installable pour ce jeu', 'No installable version for this game')))); return; }
  const { openInstallDialog, takeInstallDialogError } = await import('../steamLike');
  const choice = await openInstallDialog(title, sources, 0, Number(fresh.steam_appid || fresh.store_appid || 0), String(fresh.installed_version || ''), fresh);
  if (!choice) { const err = takeInstallDialogError(); if (err) setMsg(said.error(tr('Sélecteur de source indisponible · ', 'Source picker unavailable · ')) + err); return; }
  const src = choice.source || sources[Math.max(0, Math.min(sources.length - 1, Number(choice.sourceIndex || 0)))], opts: any = withReleaseContext({}, src, choice.downloadOnly);
  if (choice.variantId) opts.variant_id = String(choice.variantId);
  if (choice.installRoot && !choice.isDefault) opts.install_root = String(choice.installRoot);
  setMsg(tr(`Préparation de ${title}…`, `Preparing ${title}…`));
  const r = await actionRpc('install_catalog', [fresh.id, String(src.provider || ''), String(src.id || ''), opts], tr('Installation', 'Installing'), 1800000);
  if (r?.queued) { setMsg(said.ok(tr('Téléchargement ajouté · suivi dans Téléchargements', 'Download added · track it in Downloads'))); await refresh(); focusTransferRow(r.job_id); ctx.setView('downloads'); return; }
  if (!r?.ok) { if (!r?.rpc_error) setMsg(said.error(r?.error || tr('Installation impossible', 'Install failed'))); return; }
  const updated = await actionRpc('get_catalog_entry', [fresh.id], tr('Catalogue', 'Catalog'), 15000);
  const steam = updated?.id ? await ctx.syncCatalogShortcut(updated, true) : null;
  await ctx.refreshCatalogCache(); await refresh(); await done?.(updated);
  setMsg(said.ok(steam?.ok ? tr('Installé et ajouté à Steam', 'Installed and added to Steam') : tr(`Installé${steam?.error ? ' · synchronisation Steam : ' + steam.error : ''}`, `Installed${steam?.error ? ' · Steam sync: ' + steam.error : ''}`)));
}
