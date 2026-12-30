import { SettingSwitch } from './core/settingsControl';
import { useEffect, useState } from 'react';
import { cleanupCatalogPlaceholders, cancelSteamCatalogBulkOperation, steamCatalogBulkOperation } from './steamCatalogUpkeepOpen';
import { STEAM_CATALOG_POPULATION_EVENT, kickSteamCatalogPopulationAgent, steamCatalogPopulationSnapshot } from './steamCatalogPopulationAgent';
import { tr, said } from './core/i18n';

export function CatalogSteamBulkControls({ctx}:any){
  const {ButtonItem,FaSteam,PanelSectionRow,ProgressBar,actionRpc,catalogEnrichActive,catalogInfo,catalogMetadataActive,catalogSyncActive,confirmAction,passiveRpc,persistSetting,refresh,setMsg,setSyncProgress,settings,syncProgress}=ctx;
  const [population,setPopulation]=useState<any>(steamCatalogPopulationSnapshot());
  useEffect(()=>{
    let alive=true;const on=(e:any)=>{if(alive&&e?.detail)setPopulation(e.detail);};
    window.addEventListener(STEAM_CATALOG_POPULATION_EVENT,on);
    void passiveRpc('steam_catalog_population_status',[],8000).then((r:any)=>{if(alive&&r)setPopulation(r);}).catch(()=>{});
    return()=>{alive=false;window.removeEventListener(STEAM_CATALOG_POPULATION_EVENT,on);};
  },[]);
  const adding=String(population?.phase||'')==='running';
  const CLEANING=tr('Nettoyage Steam ','Steam cleanup '),localOp=steamCatalogBulkOperation(),cleaning=localOp==='cleanup'||String(syncProgress||'').startsWith(CLEANING);
  const blocked=!!syncProgress||catalogSyncActive||catalogMetadataActive||catalogEnrichActive||cleaning;
  const load=async(label:string)=>{const rows=await actionRpc('get_catalog_steam_projection',[],label,30000);return Array.isArray(rows)?rows:null;};
  const done=Number(population?.done||0),total=Number(population?.total||0),pct=total?Math.min(100,100*done/total):0;
  return <>
    <PanelSectionRow><SettingSwitch on={settings.steam_catalog_mode} layout="below"
      description={tr('Maintient noms/jaquettes des raccourcis du Catalogue déjà présents. Ce mode ne crée plus automatiquement les milliers de jeux du catalogue.','Keeps names/covers of the Catalog shortcuts already there up to date. This mode no longer creates the catalog’s thousands of games automatically.')}
      onClick={async()=>{if(blocked||adding)return;const nv=!settings.steam_catalog_mode;if(await persistSetting({steam_catalog_mode:nv}))setMsg(said.ok(tr(`Maintenance Steam automatique : ${nv?'activé':'désactivé'} · aucune création massive automatique`,`Automatic Steam upkeep: ${nv?'on':'off'} · no automatic mass creation`)));}}>
      <FaSteam /> {tr('Maintenance Steam automatique','Automatic Steam upkeep')}
    </SettingSwitch></PanelSectionRow>
    <PanelSectionRow><ButtonItem layout="below" aria-disabled={(blocked&&!adding)||undefined}
      description={tr('L’ajout continue même hors de cette page et reprend où il en était après un redémarrage.','The adding goes on even outside this page and resumes where it was after a restart.')}
      onClick={async()=>{
        if(adding){const r=await actionRpc('cancel_steam_catalog_population',[],tr('Annulation de l’ajout à Steam','Cancelling the addition to Steam'));if(r?.job)setPopulation(r.job);kickSteamCatalogPopulationAgent();setMsg(tr('■ Ajout à Steam interrompu · relancer « Ajouter tout » pour reprendre au dernier lot validé','■ Adding to Steam stopped · run Add all again to resume from the last confirmed batch'));return;}
        if(blocked)return;
        const count=Number(catalogInfo?.steam_eligible||catalogInfo?.count||0);
        if(!await confirmAction(tr('Ajouter tout le catalogue à Steam','Add the whole catalog to Steam'),tr(`Ajouter jusqu’à ${count} jeux à la bibliothèque Steam ? L’ajout continue même hors de cette page et reprend où il en était après un redémarrage.`,`Add up to ${count} games to the Steam library? The adding goes on even outside this page and resumes where it was after a restart.`),tr('Ajouter tout','Add all'),tr('Annuler','Cancel')))return;
        const r=await actionRpc('start_steam_catalog_population',[settings.catalog_artwork!==false],tr('Ajout des jeux à Steam','Adding the games to Steam'),30000);
        if(r?.job)setPopulation(r.job);
        if(r?.ok)kickSteamCatalogPopulationAgent();
        setMsg(r?.ok?said.ok(tr(`Ajout à Steam ${r?.resumed?'repris':'lancé'} en arrière-plan · cette page peut être quittée`,`Adding to Steam ${r?.resumed?'resumed':'started'} in the background · you can leave this page`)):said.error(r?.error||tr('Ajout à Steam impossible','Adding to Steam failed')));
      }}><FaSteam /> {adding?tr('Interrompre l’ajout à Steam','Stop adding to Steam'):tr('Ajouter tout le catalogue à la bibliothèque Steam…','Add the whole catalog to the Steam library…')}</ButtonItem></PanelSectionRow>
    {(adding||['cancelled','done','error'].includes(String(population?.phase||'')))&&total>0&&<PanelSectionRow><div style={{width:'100%',fontSize:'var(--gd-fs-meta,13px)',lineHeight:1.4}}><b>{tr('Ajout à Steam · ','Adding to Steam · ')}{done}/{total}</b><ProgressBar nProgress={pct} indeterminate={false}/><div style={{opacity:.65,marginTop:3}}>{pct.toFixed(1)} % · {((Number(population?.synced||0))+' '+tr((Number(population?.synced||0))>1?'traités':'traité','done'))} · {((Number(population?.failed||0))+' '+((Number(population?.failed||0))>1?tr('échecs','failures'):tr('échec','failure')))} · {((Number(population?.restarts||0))+' '+tr(((Number(population?.restarts||0))>1?'reprises':'reprise')+' auto',(Number(population?.restarts||0))>1?'auto resumes':'auto resume'))} · {String(population?.current||population?.phase||'')}</div></div></PanelSectionRow>}
    <PanelSectionRow><ButtonItem layout="below" aria-disabled={(blocked||adding)&&!cleaning||undefined}
      description={tr('Retire de Steam les raccourcis du Catalogue dont le jeu n’est pas installé. Aucun jeu ni fichier n’est supprimé.','Removes from Steam the Catalog’s shortcuts whose game is not installed. No game or file is deleted.')}
      onClick={async()=>{
        if(cleaning){cancelSteamCatalogBulkOperation();setMsg(tr('■ Annulation du nettoyage Steam demandée…','■ Steam cleanup cancellation requested…'));return;}
        if(blocked||adding)return;
        const mapped=Number(catalogInfo?.steam_mapped_shortcuts||0);
        if(!await confirmAction(tr('Alléger la bibliothèque Steam','Lighten the Steam library'),tr(`Vérifier ${mapped} raccourcis et retirer de Steam ceux des jeux qui ne sont pas installés ? Seuls les raccourcis créés par le Catalogue sont concernés ; l’opération peut être interrompue.`,`Check ${mapped} shortcuts and remove from Steam those of games that are not installed? Only shortcuts the Catalog created are concerned; it can be stopped.`),tr('Alléger Steam','Lighten Steam'),tr('Annuler','Cancel')))return;
        const rows=await load(tr('Lecture des entrées Steam provisoires','Reading the temporary Steam entries'));if(!rows){setMsg(said.error(tr('Catalogue Steam indisponible','Steam catalog unavailable')));return;}
        setSyncProgress(`${CLEANING}0/${mapped}`);const r:any=await cleanupCatalogPlaceholders(rows,(n,total)=>setSyncProgress(`${CLEANING}${n}/${total}`));setSyncProgress('');
        if(r?.cancelled)setMsg(tr(`■ Nettoyage Steam interrompu · ${r.removed||0} ${(r.removed||0)>1?'raccourcis déjà retirés':'raccourci déjà retiré'}`,`■ Steam cleanup stopped · ${r.removed||0} ${(r.removed||0)>1?'shortcuts':'shortcut'} already removed`));
        else if(r?.paused&&r?.reason==='memory')setMsg(tr(`⏸ Nettoyage Steam mis en pause · ${r.removed||0} raccourcis retirés · l’interface de Steam n’a plus assez de mémoire libre : redémarrer Steam (ou la console), puis relancer pour continuer`,`⏸ Steam cleanup paused · ${r.removed||0} shortcuts removed · Steam’s interface is low on free memory: restart Steam (or the console), then run it again to go on`));
        else if(r?.paused)setMsg(tr(`⏸ Nettoyage Steam mis en pause pendant le jeu · relancer ensuite pour continuer`,`⏸ Steam cleanup paused while you play · run it again afterwards to go on`));
        else if(r?.ok)setMsg(said.ok(tr(`Bibliothèque Steam allégée · ${r.removed||0} ${(r.removed||0)>1?'placeholders retirés':'placeholder retiré'} · ${r.cleared||0} ${(r.cleared||0)>1?'mappings nettoyés':'mapping nettoyé'} · ${r.skipped||0} ${(r.skipped||0)>1?'protégés ou non prouvés':'protégé ou non prouvé'}${r.orphans?` · ${r.orphans} ${r.orphans>1?'raccourcis de jeux disparus du catalogue retirés':'raccourci d’un jeu disparu du catalogue retiré'}`:''}`,`Steam library lightened · ${r.removed||0} ${(r.removed||0)>1?'placeholders':'placeholder'} removed · ${r.cleared||0} ${(r.cleared||0)>1?'mappings':'mapping'} cleared · ${r.skipped||0} protected or unproven${r.orphans?` · ${r.orphans} ${r.orphans>1?'shortcuts of games gone from the catalog':'shortcut of a game gone from the catalog'} removed`:''}`)));
        else setMsg(said.error(r?.error||tr('Nettoyage Steam impossible','Steam cleanup failed')));
        await refresh();
      }}>{cleaning?tr('Annuler le nettoyage Steam','Cancel the Steam cleanup'):tr('Alléger la bibliothèque Steam (placeholders du Catalogue)…','Lighten the Steam library (Catalog placeholders)…')}</ButtonItem></PanelSectionRow>
  </>;
}
