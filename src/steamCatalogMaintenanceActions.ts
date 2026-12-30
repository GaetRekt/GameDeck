import { Navigation } from '@decky/ui';
import { openDrivePicker, takeInstallDialogError } from './steamLike';
import { refreshCatalogCache, rpc, safeRpc } from './steamCatalogState';
import { syncCatalogShortcut } from './steamCatalogSync';
import { sanitizeFrontendError } from './core/frontendError';
import { sweepCommunityOrphans } from './core/communityOrphans';
import { tr, said } from './core/i18n'; import { followForgotten, forgetGone } from './core/forgetGone';
import { confirmAction } from './controllerModals';

export function buildCatalogMaintenanceActions(args:any) {
  const { g, setG, setBusy, setMsg, setTransfer, setProgress, backups, setBackups, setRollbackArmed, setArmed } = args;
const rollbackUpdate = async (confirmed = false) => {
  if(!backups.length){setMsg(tr('Aucune sauvegarde de mise à jour disponible','No update backup available'));return;}
  if(!confirmed){
    // One question in a dialog, never a second press on the same button
    const from=backups[0]?.metadata?.from_version;
    if(!await confirmAction(tr('Restaurer la version précédente','Restore the previous version'),tr(`${from ? 'La version '+from : 'La version précédente'} revient. Les fichiers modifiés depuis la mise à jour peuvent être remplacés.`,`${from ? 'Version '+from : 'The previous version'} comes back. Files changed since the update may be replaced.`),tr('Restaurer','Restore')))return;
  }
  setRollbackArmed(false);setBusy(tr('Restauration…','Restoring…'));setMsg('');
  try{
    const r=await rpc('rollback_catalog_update')(g.id);
    if(r?.ok){
      const fresh=await rpc('get_catalog_entry')(g.id);if(fresh)await syncCatalogShortcut(fresh,true);
      await refreshCatalogCache();setG(await rpc('get_catalog_entry')(g.id));setBackups([]);
      setMsg(said.ok(tr('Version précédente restaurée','Previous version restored')));
    } else setMsg(said.error(r?.error||tr('Restauration impossible','Restore failed')));
  }catch(e:any){setMsg(said.error(sanitizeFrontendError(e)));}
  finally{setBusy('');}
};

const resetUpdateMarker = async () => {
  setBusy(tr('Correction de la version…','Fixing the version…')); setMsg('');
  try {
    const r=await rpc('reset_catalog_update_marker')(g.id);
    if(r?.ok){
      await refreshCatalogCache();
      const fresh=await rpc('get_catalog_entry')(g.id); if(fresh)setG(fresh);
      setMsg(said.ok(tr(`Version déclarée rétablie${r?.to_version ? ' à '+r.to_version : ''} · fichiers inchangés`,`Declared version set back${r?.to_version ? ' to '+r.to_version : ''} · files unchanged`)));
    } else setMsg(said.error(r?.error||tr('Correction impossible','Fix failed')));
  } catch(e:any){ setMsg(said.error(sanitizeFrontendError(e))); }
  finally { setBusy(''); }
};

const verifyGame = async () => {
  setBusy(tr('Vérification…','Verifying…'));setMsg('');
  try{
    const r=await rpc('verify_catalog')(g.id);
    const failed=(r?.checks || []).filter((x:any)=>!x?.ok);
    if(r?.ok)setMsg(said.ok(tr('Installation vérifiée','Install verified'))+` · ${(r?.checks || []).length} ${((r?.checks || []).length)>1?tr('contrôles','checks'):tr('contrôle','check')} OK`);
    else if(r?.installed)setMsg(said.error(tr('Vérification : ','Verification: '))+(failed.map((x:any)=>x.label || x.id).join(', ') || r?.error || tr('problème détecté','problem found')));
    else setMsg(said.error(r?.error || tr('Vérification impossible','Verification failed')));
  }catch(e:any){setMsg(said.error(sanitizeFrontendError(e)));}
  finally{setBusy('');}
};
const repairGame = async () => {
  setBusy(tr('Réparation…','Repairing…'));setMsg('');
  try{
    const r=await rpc('repair_catalog')(g.id);
    if(r?.ok && r?.queued){
      setTransfer(r?.torrent_job || r?.install?.torrent_job || {status:'queued',progress:0});
      setProgress(Number(r?.torrent_job?.progress || r?.install?.torrent_job?.progress || 0));
      setMsg(r?.direct?said.ok(tr('Réparation en téléchargement direct','Repair as a direct download')):said.ok(tr('Réparation lancée','Repair started')));
    }else if(r?.ok){
      const fresh=await rpc('get_catalog_entry')(g.id);if(fresh)await syncCatalogShortcut(fresh,true);
      await refreshCatalogCache();setG(await rpc('get_catalog_entry')(g.id));
      const methodLabels:any={
        'launcher-restage':tr('lanceur Steam régénéré','Steam launcher rebuilt'),
        'local-rescan':tr('lanceur du jeu retrouvé','game launcher found again'),
        'reinstall':tr('fichiers restaurés','files restored'),
        'proton-rebind':tr('Proton remplacé automatiquement','Proton replaced automatically'),
        'umu-proton-fallback':tr('UMU repassé sur son Proton par défaut','UMU back on its default Proton')
      };
      setMsg(r?.repaired ? said.ok(tr('Réparé','Repaired'))+(r?.method ? ' · '+(methodLabels[r.method] || r.method) : '') : said.ok(tr('Installation saine · lanceurs régénérés','Install healthy · launchers rebuilt')));
    }else setMsg(said.error(r?.error || tr('Réparation impossible','Repair failed')));
  }catch(e:any){setMsg(said.error(sanitizeFrontendError(e)));}
  finally{setBusy('');}
};

const detach = async () => {
  setBusy(tr('Détachement…','Detaching…'));setMsg('');
  try {
    const r=await rpc('detach_catalog')(g.id);
    if(r?.ok){
      await refreshCatalogCache();
      setMsg(said.ok(tr('Gestion du Catalogue retirée · raccourci et fichiers conservés','Catalog management removed · shortcut and files kept')));void sweepCommunityOrphans();
      setTimeout(()=>{ try { Navigation.Navigate('/library'); } catch {} },500);
    } else setMsg(said.error(r?.error || tr('Détachement impossible','Detach failed')));
  } catch(e:any){setMsg(said.error(sanitizeFrontendError(e)));}
  finally{setBusy('');}
};

const uninstall = async (confirmed = false, allowExternal = false) => {
  try {
    // Asked in a dialog when the caller did not ask already, never by a second press
    if (!confirmed && !await confirmAction(tr('Désinstaller ce jeu','Uninstall this game'),tr('Les fichiers du jeu sont supprimés du disque ; sa fiche reste dans le Catalogue.','The game’s files are deleted from the drive; its page stays in the Catalog.'),tr('Désinstaller','Uninstall'))) return;
    setArmed(false);
    setBusy(tr('Désinstallation…','Uninstalling…'));
    const r = await safeRpc('uninstall_catalog', g.id, !!allowExternal);
    if (r?.ok) {
      const fresh = await rpc('get_catalog_entry')(g.id);
      await syncCatalogShortcut(fresh, true);
      await refreshCatalogCache();
      const reconciled = await rpc('get_catalog_entry')(g.id);
      setG(reconciled || fresh);
      setMsg(said.ok(tr('Désinstallé — entrée conservée, état passé à Installer','Uninstalled — entry kept, back to Install')));
      void sweepCommunityOrphans();
    } else setMsg(said.error(r?.error || tr('Échec','Failed')));

  } catch (e: any) {
    setMsg(said.error(sanitizeFrontendError(e?.message || e || tr('Erreur','Error'))));
  } finally {
    setBusy('');
  }
};
const forget = async () => {   // a game whose files were removed by hand
  setBusy(tr('Retrait de la liste…','Removing from the list…'));setMsg('');
  try {
    const call=(name:string,params:any[])=>safeRpc(name,...params),r=await forgetGone(g.installed_game_id,g.title,call,confirmAction);
    if(!r)return;if(!r.ok){setMsg(said.error(r.text));return;}
    const fresh=await followForgotten(g.id,call,{syncCatalogShortcut,refreshCatalogCache});
    if(fresh)setG(fresh);setMsg(said.ok(r.text));void sweepCommunityOrphans();
  } catch(e:any){setMsg(said.error(sanitizeFrontendError(e)));}
  finally{setBusy('');}
};
const moveGame = async () => {
  try {
    const lib = g.installed_game_id ? await safeRpc('get_game', g.installed_game_id) : null;
    const current = String(lib?.install_dir || '');
    const target = await openDrivePicker(tr('Déplacer le dossier d’installation','Move the install folder'), current);
    if (!target) {
      const err = takeInstallDialogError();
      if (err) setMsg(said.error(tr('Sélecteur de disque indisponible : ','Drive picker unavailable: ')) + err);
      return;
    }
    setBusy(tr('Déplacement…','Moving…')); setMsg(tr('Déplacement en cours · progression dans le Centre d’opérations','Moving · progress in the Operations center'));
    const r = await safeRpc('move_game', g.installed_game_id, target);
    if (r?.ok) {
      const fresh = await rpc('get_catalog_entry')(g.id); if (fresh) await syncCatalogShortcut(fresh, true);
      await refreshCatalogCache(); setMsg(r.warning ? '⚠ ' + r.warning : said.ok(tr('Jeu déplacé','Game moved')));
    } else setMsg(r?.cancelled ? tr('Déplacement annulé','Move cancelled') : said.error(r?.error || tr('Déplacement impossible','Move failed')));

  } catch (e: any) {
    setMsg(said.error(sanitizeFrontendError(e?.message || e || tr('Erreur','Error'))));
  } finally {
    setBusy('');
  }
};
  return { rollbackUpdate, resetUpdateMarker, verifyGame, repairGame, detach, uninstall, forget, moveGame };
}
