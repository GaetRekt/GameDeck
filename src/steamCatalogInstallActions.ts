import {confirmedGameUpdate} from './core/confirmedGameUpdate';
import {withReleaseContext,releaseListError,blockedReleaseList,emptyReleaseList} from './core/releaseListContext';
import { openInstallDialog, openUpdateReleaseDialog, takeInstallDialogError } from './steamLike';
import { confirmAction } from './controllerUx';
import type { CatalogGame } from './steamCatalogState';
import { refreshCatalogCache, rpc, safeRpc, safeRpcWithin } from './steamCatalogState';
import { syncCatalogShortcut } from './steamCatalogSync';
import { sanitizeFrontendError } from './core/frontendError';
import { buildTransferActions } from './steamCatalogTransferActions';
import { tr, said } from './core/i18n';

export function buildCatalogInstallActions(args:any, sources:any[], source:any) {
  const { g, setG, appId, sourceIndex, setSourceIndex, setBusy, setMsg, transfer, setTransfer, setProgress } = args;
const currentRouteGame = async (): Promise<CatalogGame | null> => {
  if (!(appId > 0)) {
    const fresh=await safeRpc('get_catalog_entry',g.id);
    return fresh?.id ? fresh : g;
  }
  const fresh=await safeRpc('get_catalog_by_appid',appId);
  if (!fresh?.id) { setMsg(said.error(tr('Fiche du Catalogue introuvable pour ce raccourci · actualiser le catalogue','No Catalog page for this shortcut · refresh the catalog'))); return null; }
  if (String(fresh.id) !== String(g.id)) {
    setG(fresh);
    setSourceIndex(0); setTransfer(null); setProgress(0); setMsg(said.ok(tr('Fiche actualisée pour le jeu courant · relancer l’action','Page refreshed for the current game · run the action again')));
    return null;
  }
  return fresh;
};
const install = async () => {
  const current=await currentRouteGame();
  if(!current)return;
  let currentSources=(current.sources || []).filter((s:any)=>String(s?.kind||'').toLowerCase()!=='metadata'&&!!String(s?.id||'').trim());
  setBusy(tr('Actualisation des versions…','Refreshing the versions…'));let none=tr('Aucune version installable dans les sources actuelles','No installable version in the current sources');
  try{
    const live=await safeRpcWithin(45000,'get_catalog_release_choices',current.id);
    if(releaseListError(live)){setMsg(said.error(releaseListError(live)));return;}
    if(live?.ok&&Array.isArray(live.items)){none=emptyReleaseList(live,none);currentSources=live.items.filter((s:any)=>String(s?.kind||'').toLowerCase()!=='metadata'&&!!String(s?.id||'').trim());
      if(live.items.length)setG((prev:any)=>String(prev?.id||'')===String(current.id)?{...prev,sources:live.items,source_count:live.items.length}:prev);}  // The page counts what the window lists
  }finally{setBusy('');}
  if(!currentSources.length){setMsg(said.error(none));return;}
  // Steam-like install dialog: edition + drive + required space. Cancel = nothing.
  const choice = await openInstallDialog(String(current.title || ''), currentSources, Math.min(sourceIndex,Math.max(0,currentSources.length-1)), Number(current.store_appid || 0), String(current.installed_version || ''),current);
  if (!choice) {
    const err = takeInstallDialogError();
    if (err) setMsg(said.error(tr('Fenêtre d’installation indisponible : ','Install window unavailable: ')) + err);
    return;
  }
  const snapshot=Array.isArray(choice?.sourcesSnapshot)&&choice.sourcesSnapshot.length?choice.sourcesSnapshot:currentSources;
  const chosen = choice?.source || snapshot[Math.min(Number(choice.sourceIndex || 0), Math.max(0, snapshot.length - 1))] || currentSources[Math.min(Number(choice.sourceIndex || 0), Math.max(0, currentSources.length - 1))] || source;
  setSourceIndex(Number(choice.sourceIndex || 0));
  const retrying=['error','failed','torrent-error'].includes(String(transfer?.status||''));
  setBusy(tr('Démarrage du téléchargement…','Starting the download…'));
  setProgress(0);
  setMsg(retrying?tr('Relance du téléchargement…','Restarting the download…'):tr('Préparation du transfert du Catalogue…','Preparing the Catalog transfer…'));
  if(retrying){
    // Keep the exact same Steam focus node, but retire the stale error immediately.
    // The unified feed will replace this optimistic snapshot with the real new job.
    setTransfer({...transfer,status:'queued',state:'retrying',progress:0,error:'',retrying:true,created_at:Math.floor(Date.now()/1000)});
  }
  try {
    const options: any = withReleaseContext(choice.installRoot && !choice.isDefault ? { install_root: choice.installRoot } : {},chosen,choice.downloadOnly);
    if (choice.variantId) options.variant_id = String(choice.variantId);
    const r = await rpc('install_catalog')(current.id, chosen?.provider || '', chosen?.id || '', options);
    if (r?.ok && r?.queued) {
      setTransfer(r.torrent_job || {status:'queued',progress:0}); setProgress(Number(r?.torrent_job?.progress || 0)); try{window.dispatchEvent(new CustomEvent('gamedeck-transfer-changed',{detail:{catalog_id:current.id,status:'queued'}}));}catch{} setMsg(r?.reused_payload?(String(r?.torrent_job?.status||'')==='installing'?said.ok(tr('Fichier local retrouvé · installation reprise','Local file found · install resumed')):said.ok(tr('Fichier local retrouvé · prêt à reprendre l’installation','Local file found · ready to resume the install'))):r?.direct?said.ok(tr('Téléchargement direct ajouté · volumes gérés automatiquement','Direct download added · volumes handled automatically')):said.ok(tr('Téléchargement lancé','Download started')));
    } else if (r?.ok) {
      const fresh = await rpc('get_catalog_entry')(current.id);
      const sr = await syncCatalogShortcut(fresh, true);
      await refreshCatalogCache();
      setG(await rpc('get_catalog_entry')(current.id));
      setMsg(
        sr?.ok ? said.ok(tr('Installé — raccourci Steam mis à jour','Installed — Steam shortcut updated')) : said.ok(tr('Installé · Steam: ','Installed · Steam: '))+(sr?.error || tr('sync impossible','sync failed')),
      );
    } else {
      const error=String(r?.error || tr('Échec','Failed'));
      if(retrying)setTransfer({...transfer,status:'error',progress:0,error,created_at:Math.floor(Date.now()/1000)});
      setMsg(said.error(error));
    }
  } catch (e: any) {
    const error=sanitizeFrontendError(e);
    if(retrying)setTransfer({...transfer,status:'error',progress:0,error,created_at:Math.floor(Date.now()/1000)});
    setMsg(said.error(error));
  } finally {
    setBusy('');
  }
};
const releaseChoices = (sources || []).filter((s:any) => String(s?.kind || '').toLowerCase() !== 'metadata' && !!String(s?.id || '').trim());
const updateGame = async () => {
  const current=await currentRouteGame();
  if(!current)return;
  // Open immediately with the persisted/cache-backed releases. A live provider
  // refresh happens inside the modal and must never hold the controller on a spinner.
  const currentChoices=(current.sources || [])
    .filter((s:any) => String(s?.kind || '').toLowerCase() !== 'metadata' && !!String(s?.id || '').trim());
  const preferred=currentChoices.findIndex((s:any)=>String(s?.provider||'')===String(current.update_provider||'') && String(s?.id||'')===String(current.update_source_id||''));
  const refreshChoices=async()=>{
    const live=await safeRpcWithin(45000,'get_catalog_release_choices',current.id);
    if(releaseListError(live))throw blockedReleaseList(releaseListError(live));
    if(live?.ok&&Array.isArray(live.items)&&!live.items.length)throw blockedReleaseList(emptyReleaseList(live,tr('Aucune version disponible dans la source actuelle','No version available in the current source')));
    const rows=(live?.ok&&Array.isArray(live?.items)?live.items:[])
      .filter((s:any)=>String(s?.kind||'').toLowerCase()!=='metadata'&&!!String(s?.id||'').trim());
    if(rows.length){
      setG((prev:any)=>String(prev?.id||'')===String(current.id)?{...prev,sources:rows,source_count:rows.length}:prev);
      return rows;
    }
    return currentChoices;
  };
  const choice=await openUpdateReleaseDialog(String(current.title||''),currentChoices,preferred>=0?preferred:0,Number(current.store_appid||0),String(current.installed_version||''),refreshChoices,current);
  if(!choice){
    // The native Steam button is derived from g.installed. A background catalogue
    // poll can race the release modal and briefly publish a stale uninstalled row;
    // cancelling must therefore reconcile the authoritative library state now rather
    // than requiring the user to leave/re-open the game sheet to recover “Jouer”.
    const restored=await safeRpc('get_catalog_entry',current.id);
    if(restored?.id)setG(restored);
    const err=takeInstallDialogError();if(err)setMsg(said.error(tr('Sélecteur de version indisponible : ','Version picker unavailable: '))+err);return;
  }
  const snapshot=Array.isArray(choice?.sourcesSnapshot)&&choice.sourcesSnapshot.length?choice.sourcesSnapshot:currentChoices;
  const legacyIndex=Math.min(Number(choice.sourceIndex||0),Math.max(0,currentChoices.length-1));
  const chosen=choice?.source || snapshot[Math.min(Number(choice.sourceIndex||0),Math.max(0,snapshot.length-1))] || currentChoices[legacyIndex];
  if(!chosen){setMsg(said.error(tr('Version sélectionnée introuvable','Selected version not found')));return;}
  const selectedVersion=String(chosen?.version||'').trim() || tr('inconnue','unknown');
  const options:any=withReleaseContext({},chosen,choice.downloadOnly);
  if(choice.variantId)options.variant_id=String(choice.variantId);
  if(!String(current.installed_version||'').trim()){
    const ok=await confirmAction(tr('Version locale inconnue','Unknown local version'), tr(`Le Catalogue ne peut pas comparer l’installation actuelle avec la version ${selectedVersion}. L’appliquer quand même dans le dossier actuel ?`,`The Catalog can’t compare your install with version ${selectedVersion}. Apply it anyway in the current folder?`), tr('Appliquer','Apply'));
    if(!ok)return;
    options.allow_unknown_local=true;
  }
  setBusy(tr(`Mise à jour vers ${selectedVersion}…`,`Updating to ${selectedVersion}…`));setMsg('');
  try {
    const r=await confirmedGameUpdate(opts=>rpc('update_catalog')(current.id,chosen?.provider||'',chosen?.id||'',opts),options,confirmAction);
    if(r?.cancelled)return;
    if(r?.ok && r?.queued){
      setTransfer(r.torrent_job || {status:'queued',progress:0,update_mode:true});setProgress(Number(r?.torrent_job?.progress || 0));
      setMsg(r?.direct?said.ok(tr(`Mise à jour ${r?.from_version || ''} → ${r?.to_version || ''} en téléchargement direct`,`Update ${r?.from_version || ''} → ${r?.to_version || ''} as a direct download`)):said.ok(tr(`Mise à jour ${r?.from_version || ''} → ${r?.to_version || ''} lancée`,`Update ${r?.from_version || ''} → ${r?.to_version || ''} started`)));
    } else if(r?.ok){
      const fresh=await rpc('get_catalog_entry')(current.id);if(fresh)await syncCatalogShortcut(fresh,true);await refreshCatalogCache();setG(await rpc('get_catalog_entry')(current.id));setMsg(said.ok(tr('Mise à jour terminée','Update complete')));
    } else setMsg(said.error(r?.error || tr('Échec mise à jour','Update failed')));
  } catch(e:any){setMsg(said.error(sanitizeFrontendError(e)));} finally {setBusy('');}
};
  // Transfer controls live in steamCatalogTransferActions (error-safe, truthful cancel).
  return { releaseChoices, install, updateGame, ...buildTransferActions(args) };
}
