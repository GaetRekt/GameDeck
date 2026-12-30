import { nativeRemovalAction } from './core/nativeRemovalFocus';
import { openSavesDialog, readableSourceName, showManageMenu } from './steamLike';
import { confirmAction, openControllerPanel, pickFolder, promptControllerText } from './controllerUx'; import { rpc, runSteamShortcut } from './steamCatalogState';
import { CatalogExtrasPanel, openExternal } from './steamCatalogPanels';
import { sanitizeFrontendError } from './core/frontendError';
import { gameRepairMenuItems } from './steamCatalogRepairMenu';
import { autoUpdateMenuItem } from './steamCatalogAutoUpdateMenu'; import { protonMenuItems } from './steamCatalogProtonMenu';
import { groupManageItems } from './core/manageMenuGroups';
import { tr, said } from './core/i18n'; import { confirmDestructive } from './core/destructiveConfirm'; import { uninstallConfirm } from './core/uninstallConfirm';
export function buildCatalogManageMenu(args:any, sources:any[], maintenance:any, installActions:any = {}) {
  const { g, setG, setBusy, setMsg, backups, winDeps, installWindowsDeps } = args; const { verifyGame, repairGame, moveGame, rollbackUpdate, resetUpdateMarker, detach, uninstall, forget } = maintenance;
  const { updateGame, releaseChoices = [] } = installActions || {};
const openManage = (evt: any, launchers: {label: string; onSelected: () => void}[] = []) => {
  const items: any[] = [...launchers], gone = g.installation_state === 'missing' && !g.steam_native_link;   // its files are gone: nothing to update nor to uninstall
  if (!gone && (g.update_available || g.update_unknown_version) && typeof updateGame === 'function') items.push({ label: releaseChoices.length > 1 ? tr(`Mettre à jour · choisir parmi ${releaseChoices.length} versions…`,`Update · choose from ${releaseChoices.length} versions…`) : (g.update_unknown_version ? tr('Appliquer la version disponible…','Apply the available version…') : tr('Mettre à jour','Update')+(g.update_version ? ` · ${g.update_version}` : '')), onSelected: () => void updateGame() });
  else if (!gone && g.installed && typeof updateGame === 'function') items.push({ label: tr('Réappliquer / choisir une version…','Reapply / choose a version…'), onSelected: () => void updateGame() });
  if (!gone && g.installed) items.push(autoUpdateMenuItem(g, setMsg, () => evt?.currentTarget || evt?.target));
  if (g.installed) {
    if (gone) items.unshift({ label: tr('Réinstaller','Reinstall'), onSelected: () => void repairGame() }, { label: tr('Retirer de la liste…','Remove from the list…'), onSelected: () => void forget() });
    else if (g.steam_native_link) {
      items.push({ label: tr('Ne plus gérer ce jeu Steam (conserver l’installation)','Stop managing this Steam game (keep the install)'), onSelected: async () => {
        if (await confirmAction(tr('Ne plus gérer ce jeu Steam','Stop managing this Steam game'), tr('Steam conserve entièrement le jeu, son manifeste, son dossier et son bouton Jouer. Le Catalogue retire seulement son suivi et ses mises à jour.','Steam keeps the whole game, its manifest, its folder and its Play button. The Catalog only drops its tracking and its updates.'), tr('Confirmer','Confirm'))) void detach();
      } });
    } else if (g.adopted_external) {
      items.push({ label: tr('Désinstaller les fichiers du jeu…','Uninstall the game files…'), tone: 'destructive', onSelected: async () => {
        if (await confirmDestructive(tr('Désinstaller les fichiers du jeu','Uninstall the game files'), tr(`« ${g.title} » est une installation adoptée. Supprimer le dossier enregistré et ses fichiers ? Les fichiers non créés par le Catalogue seront aussi supprimés.`,`“${g.title}” is an adopted install. Delete its recorded folder and its files? Files not created by the Catalog are deleted too.`), tr('Supprimer les fichiers','Delete the files'))) void uninstall(true, true);
      } });
      items.push({ label: tr('Ne plus gérer ce jeu (conserver les fichiers)','Stop managing this game (keep the files)'), onSelected: async () => {
        if (await confirmAction(tr('Ne plus gérer ce jeu','Stop managing this game'), tr('Le raccourci et les fichiers sont conservés ; seules les mises à jour automatiques s’arrêtent.','The shortcut and the files are kept; only the automatic updates stop.'), tr('Confirmer','Confirm'))) void detach();
      } });
    } else {
      items.push({ label: tr('Désinstaller…','Uninstall…'), tone: 'destructive', onSelected: nativeRemovalAction(evt?.currentTarget || evt?.target || null,String(g.title||''),()=>uninstall(true,false),uninstallConfirm(String(g.id||''),rpc)) });
    }
    items.push('separator');
  }
  // No « Configuration de la manette » here — Steam's own gear on the same page has it.
  if (Number(g.launch_failures || 0) >= 3) items.push({ label: tr('Forcer le lancement','Force launch'), onSelected: () => void launchManaged(true) });
  const seenSourcePages=new Set<string>();
  for (const src of sources) {
    const url=String((src as any)?.page_url||'').trim();
    if(!/^https:\/\//i.test(url)||seenSourcePages.has(url)||seenSourcePages.size>=6)continue;
    seenSourcePages.add(url);
    const name=readableSourceName(src);
    items.push({ label: tr(`Ouvrir la page source · ${name}`,`Open the source page · ${name}`), group: 'sources', onSelected: () => openExternal(url) });
  }
  items.push({ label: tr('Vérifier l’intégrité des fichiers','Verify the integrity of the files'), group: 'files', onSelected: () => void verifyGame() });
  items.push({ label: tr('Réparer l’installation','Repair the install'), group: 'files', onSelected: () => void repairGame() });items.push(...protonMenuItems(g,setMsg));
  items.push(...gameRepairMenuItems({...args,anchor:()=>evt?.currentTarget||evt?.target},sources).map((item:any)=>({...item,group:'files'})));
  if (!g.adopted_shortcut && !g.steam_native_link && g.installed_game_id) items.push({ label: tr('Déplacer le dossier d’installation…','Move the install folder…'), group: 'files', onSelected: () => void moveGame() });
  if (backups.length) items.push({ label: tr('Restaurer la version précédente…','Restore the previous version…'), group: 'files', onSelected: async () => {
    const from = backups[0]?.metadata?.from_version;
    if (await confirmAction(tr('Restaurer la version précédente','Restore the previous version'), tr(`Revenir${from ? ' à la version ' + from : ' à la version précédente'} ? Les fichiers modifiés depuis la mise à jour peuvent être remplacés.`,`Go back to ${from ? 'version ' + from : 'the previous version'}? Files changed since the update may be replaced.`), tr('Restaurer','Restore'))) void rollbackUpdate(true);
  } });
  else if (g.installed && typeof resetUpdateMarker === 'function') items.push({ label: tr('Corriger l’état après une mise à jour…','Fix the state after an update…'), group: 'files', onSelected: async () => {
    if (await confirmAction(tr('Corriger l’état de mise à jour','Fix the update state'), tr('Aucune sauvegarde de fichiers n’est disponible. Le Catalogue peut rétablir uniquement la version déclarée précédente pour permettre de retester une version ; aucun fichier du jeu ne sera supprimé ni restauré.','No file backup is available. The Catalog can only set back the previously declared version so that a version can be tested again; no game file is deleted or restored.'), tr('Corriger la version','Fix the version'))) void resetUpdateMarker();
  } });
  items.push({ label: tr('Sauvegardes…','Saves…'), onSelected: () => { if (!openSavesDialog(g.id, String(g.title || ''), pickFolder, confirmAction)) setMsg(said.error(tr('Fenêtre de sauvegardes indisponible','Saves window unavailable'))); } });
  if (winDeps?.windows && (winDeps?.items || []).length) { const failedCount=Array.isArray(winDeps?.failed)?winDeps.failed.length:0; items.push({ label: winDeps.pending ? tr(`Installer les composants Windows requis (${winDeps.items.length})`,`Install the required Windows components (${winDeps.items.length})`) : failedCount ? tr(`Réinstaller les composants Windows (${failedCount} échec${failedCount>1?'s':''})`,`Reinstall the Windows components (${failedCount} failed)`) : tr('Réinstaller les composants Windows','Reinstall the Windows components'), group: winDeps.pending ? undefined : 'files', onSelected: () => void installWindowsDeps() }); }
  items.push({ label: tr('Diagnostic métadonnées / images…','Metadata / images diagnostics…'), group: 'sheet', onSelected: () => {
    if(!openControllerPanel(`${tr('Diagnostic','Diagnostic')} · ${String(g.title||tr('Jeu','Game'))}`, <CatalogExtrasPanel g={g} onRefresh={setG} autoDiagnose/>)) setMsg(said.error(tr('Fenêtre de diagnostic indisponible','Diagnostics window unavailable')));
  } });
  const editLocalVersion=async()=>{
    const v=await promptControllerText(tr('Version locale','Local version'), tr('Indiquer la version actuellement installée pour comparer correctement les mises à jour.','Enter the version installed now so that updates are compared correctly.'), String(g.installed_version || ''), tr('ex. 1.0.0','e.g. 1.0.0'));
    if(!v)return;
    setBusy('Version…');
    try{const r=await rpc('set_adopted_version')(g.id,v);if(r?.ok){setG(r.catalog||g);setMsg(said.ok(tr(`Version locale définie : ${v}`,`Local version set: ${v}`)));}else setMsg(said.error(r?.error||tr('Version invalide','Invalid version')));}
    catch(e:any){setMsg(said.error(sanitizeFrontendError(e)));}
    finally{setBusy('');} };
  if (g.adopted_shortcut) items.push({ label: g.installed_version ? tr(`Corriger la version locale (${g.installed_version})…`,`Fix the local version (${g.installed_version})…`) : tr('Définir la version locale…','Set the local version…'), group: 'sheet', onSelected: editLocalVersion });
  if (g.steam_native_link && !g.adopted_shortcut) items.push({ label: g.installed_version ? tr(`Corriger la version locale (${g.installed_version})…`,`Fix the local version (${g.installed_version})…`) : tr('Définir la version locale…','Set the local version…'), group: 'sheet', onSelected: editLocalVersion });
  items.push({ label: tr('Métadonnées, DLC et cloud…','Metadata, DLC and cloud…'), group: 'sheet', onSelected: () => {
    if(!openControllerPanel(`${tr('Catalogue','Catalog')} · ${String(g.title||tr('Jeu','Game'))}`, <CatalogExtrasPanel g={g} onRefresh={setG}/>)) setMsg(said.error(tr('Fenêtre avancée indisponible','Advanced window unavailable')));
  } });
  const anchor = evt?.currentTarget || evt?.target;
  if (!showManageMenu(anchor, tr('Options du Catalogue','Catalog options'), groupManageItems(items, (title, entries) => showManageMenu(anchor, title, entries as any), () => setMsg(said.error(tr('Menu indisponible','Menu unavailable')))) as any)) setMsg(said.error(tr('Menu de gestion indisponible','Manage menu unavailable')));
};
const launchManaged = async (force = false) => {
  const installState=String(g?.installation_state||'');
  if(g?.install_present===false || ['missing','degraded','offline','not-installed'].includes(installState)){
    setMsg(installState==='offline'?said.error(tr('Stockage du jeu hors ligne · reconnecter le disque puis réessayer','Game storage offline · reconnect the drive, then try again')):said.error(installState==='missing'?tr('Fichiers introuvables · réinstaller le jeu ou le retirer de la liste','Files missing · reinstall the game or remove it from the list'):tr('Installation introuvable · passer par « Réparer l’installation »','Install not found · use “Repair the install”')));
    return;
  }
  try {
    if (winDeps?.pending && winDeps?.auto !== false) await installWindowsDeps();
    setBusy(tr('Lancement…','Launching…'));
    if (g.steam_appid && runSteamShortcut(Number(g.steam_appid))) {
      setMsg(said.ok(tr('Lancement via Steam','Launching through Steam')));
      return;
    }
    if(g.adopted_shortcut){setMsg(said.error(tr('Steam ne lance pas ce raccourci pour l’instant : ouvrir la page du jeu.','Steam does not start this shortcut right now: open the game page.')));return;}
    const r = await rpc('launch_catalog')(g.id, force);
    setMsg(r?.ok ? said.ok(tr('Lancé','Launched')) : said.error(r?.error || tr('Échec','Failed')));
  } catch (e:any) {
    setMsg(said.error(sanitizeFrontendError(e)));
  } finally {
    setBusy('');
  }
};
  return { openManage, play: launchManaged };
}
