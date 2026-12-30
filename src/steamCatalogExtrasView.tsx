import {StoreFilterControl,StoreFilterStyles} from './core/storeFilterControl';
import {AUTO_UPDATE_CHOICES} from './core/autoUpdateChoices';
import { ButtonItem, PanelSection, PanelSectionRow } from '@decky/ui';
import { FaCloud, FaPuzzlePiece, FaInfoCircle, FaSearch, FaTools, FaCheckCircle, FaRegCircle } from 'react-icons/fa';
import type { CatalogGame } from './steamCatalogState';
import { secondaryActionStyle } from './steamCatalogStyles';
import { BusyButton } from './controllerBusyButton';
import { tr } from './core/i18n';
import { gx } from './core/gdLook';
// the charter's meta size (16 px times the text scale), written once here
const FS_META = 'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))';
// In this panel the actions are a column: each takes the width of the panel, like the two rows above them. With the
// compact style of a game page's action bar they were as wide as their words, seven widths one under the other.
const panelActionStyle = { ...secondaryActionStyle, display: 'flex', width: '100%', marginBottom: 6 } as const;

export function CatalogExtrasView({ g, x }: { g: CatalogGame; x: any }) {
  const caps = x.data?.capabilities || {}, ach = x.data?.achievements || [], e = g.enrichment || {};
  const artKeys=Object.entries(g.artwork||{}).filter(([,v])=>!!v).map(([k])=>k);
  const hasMeta=!!(e.description || (e.genres||[]).length || (e.developers||[]).length || e.release_date);
  const hasId=!!(Number(g.store_appid||0)||Number((g as any).steam_appid||0)||(g as any).sgdb_game_id||e.igdb_id);
  const diag=x.metadataDiagnostic;
  const installDiag=diag?.installation||{};
  const installJob=installDiag?.job||{};
  const installGame=installDiag?.game||{};
  const installTrace=Array.isArray(installJob?.trace)?installJob.trace:[];
  const updateCfg=x.data?.config||{};const autoMode=String(updateCfg.auto_update||'inherit');const channel=updateCfg.update_channel||{};
  const channelLabel=String(channel.label||channel.origin_source||channel.source_family||channel.provider||tr('sera mémorisé à la prochaine installation ou mise à jour','will be remembered at the next install or update'));
  return <div style={{ marginTop: 8 }}>
    {g.installed&&<PanelSection title={tr('Mises à jour','Updates')}>
      <PanelSectionRow><StoreFilterStyles/><StoreFilterControl label={tr('Mise à jour automatique','Automatic update')} value={autoMode} defaultValue="inherit" options={AUTO_UPDATE_CHOICES.map(([data,label])=>({data,label}))} onChange={x.setAutoUpdate}/></PanelSectionRow>
      <PanelSectionRow><div style={{fontSize:FS_META,lineHeight:1.4,opacity:.75}}>{tr('Une sélection manuelle d’une version recale le canal sur cette source.','Picking a version by hand moves the channel to that source.')}</div></PanelSectionRow>
      <PanelSectionRow><div style={{fontSize:FS_META,lineHeight:1.4,opacity:.75,wordBreak:'break-word'}}><b>{tr('Canal épinglé','Pinned channel')}</b> · {channelLabel}<br/>{tr('Les mises à jour automatiques restent sur cette famille de source (ex. LinuxRuleZ → LinuxRuleZ) ; le Catalogue ne bascule pas silencieusement vers une autre source.','Automatic updates stay on this source family (e.g. LinuxRuleZ → LinuxRuleZ); the Catalog never quietly switches to another source.')}</div></PanelSectionRow>
      {!!x.updateHistory?.manifests?.length&&<PanelSectionRow><div style={{fontSize:FS_META,lineHeight:1.4,opacity:.75}}><b>{tr('Dernière empreinte de mise à jour','Last update fingerprint')}</b> · {((Number(x.updateHistory.manifests[0]?.created_count||0))+' '+((Number(x.updateHistory.manifests[0]?.created_count||0))>1?tr('créés','created'):tr('créé','created')))} · {((Number(x.updateHistory.manifests[0]?.modified_count||0))+' '+((Number(x.updateHistory.manifests[0]?.modified_count||0))>1?tr('remplacés','replaced'):tr('remplacé','replaced')))}{Number(x.updateHistory.manifests[0]?.retired_count||0)>0?` · ${Number(x.updateHistory.manifests[0].retired_count)} ${(Number(x.updateHistory.manifests[0].retired_count))>1?tr('de l’ancienne version retirés','removed from the old version'):tr('de l’ancienne version retiré','removed from the old version')}`:''}{tr(' · liste des fichiers gardée même sans copie complète.',' · file list kept even without a full copy.')}</div></PanelSectionRow>}
    </PanelSection>}
    <PanelSection title={tr('Métadonnées','Metadata')}>
      <PanelSectionRow><BusyButton style={panelActionStyle} busy={!!x.busy} onClick={()=>x.chooseGame()}><FaSearch /> {tr('Choisir le jeu sur Steam…','Choose the game on Steam…')}</BusyButton></PanelSectionRow>
      <PanelSectionRow><ButtonItem layout="below" description={x.storeId ? tr(`Numéro Steam actuel : ${x.storeId}`,`Current Steam number: ${x.storeId}`) : tr('Aucun numéro Steam imposé · reconnaissance automatique conseillée','No Steam number set · automatic recognition advised')} aria-disabled={(!!x.busy)||undefined} onClick={(event:any)=>{if(!!x.busy)return;return ((x.editStoreId) as any)(event);}}>{tr('Numéro Steam à la main…','Steam number by hand…')}</ButtonItem></PanelSectionRow>
      <PanelSectionRow><BusyButton style={panelActionStyle} busy={!!x.busy} onClick={x.pairSteamPage}>{tr('Envoyer la page Steam depuis mon téléphone…','Send the Steam page from my phone…')}</BusyButton></PanelSectionRow>
      <PanelSectionRow><BusyButton style={panelActionStyle} busy={!!x.busy} onClick={x.autoEnrich}><FaInfoCircle /> {x.busy === tr('Recherche Steam…','Searching Steam…') ? tr('Recherche…','Searching…') : tr('Trouver automatiquement sur Steam','Find on Steam automatically')}</BusyButton></PanelSectionRow>
      <PanelSectionRow><BusyButton style={panelActionStyle} busy={!!x.busy} onClick={x.externalEnrich}>{tr('Infos hors Steam (IGDB / PCGamingWiki)','Info outside Steam (IGDB / PCGamingWiki)')}</BusyButton></PanelSectionRow>
      <PanelSectionRow><BusyButton style={panelActionStyle} busy={!!x.busy || !Number(x.storeId || 0)} onClick={x.enrich}><FaInfoCircle /> {x.busy === tr('Métadonnées Steam…','Steam metadata…') ? tr('Chargement…','Loading…') : tr('Enrichir depuis Steam','Fill in from Steam')}</BusyButton></PanelSectionRow>
      <PanelSectionRow><BusyButton style={panelActionStyle} busy={!!x.busy} onClick={x.sgdbEnrich}><FaInfoCircle /> {x.busy === 'SteamGridDB…' ? 'SteamGridDB…' : 'Artwork SteamGridDB'}</BusyButton></PanelSectionRow>
      <PanelSectionRow><div style={{display:'flex',gap:8,flexWrap:'wrap',fontSize:FS_META}}><b>{artKeys.length?'IMG OK':'IMG MISS'}</b><b>{hasMeta?'META OK':'META PARTIAL'}</b><b>{hasId?'ID BOUND':'ID UNBOUND'}</b>{artKeys.length>0&&<span style={{opacity:.65}}>{artKeys.join(', ')}</span>}</div></PanelSectionRow>
      <PanelSectionRow><BusyButton style={panelActionStyle} busy={!!x.busy} onClick={()=>x.diagnoseMetadata(false)}><FaSearch /> {tr('Diagnostiquer nom / bind / images','Diagnose name / bind / images')}</BusyButton></PanelSectionRow>
      <PanelSectionRow><BusyButton style={panelActionStyle} busy={!!x.busy} onClick={()=>x.diagnoseMetadata(true)}><FaTools /> {tr('Réparer les informations et les images','Repair details and images')}</BusyButton></PanelSectionRow>
      {diag?.ok&&<PanelSectionRow><div style={{fontSize:FS_META,lineHeight:1.4,wordBreak:'break-word'}}><b>Diagnostic · {String(diag.reason||'')}</b><div style={{opacity:.7}}>{tr('Normalisé : ','Normalized: ')}{diag.identity?.normalized_title||'—'}</div><div style={{opacity:.7}}>{tr('Alias : ','Aliases: ')}{(diag.identity?.aliases||[]).slice(0,5).join(' · ')||'—'}</div>{Object.entries(diag.providers||{}).map(([name,p]:any)=><div key={name}><b>{name}</b> · {p.reason||'—'}{p.name?` · ${p.name}`:''}{Number(p.score||p.best?.score)>0?` · ${Math.round(Number(p.score||p.best?.score)*100)} %`:''}{(p.artwork||[]).length?` · IMG ${p.artwork.join(',')}`:''}</div>)}</div></PanelSectionRow>}
      {!!(e.description || g.description) && <PanelSectionRow><div style={{ fontSize:FS_META, opacity: .82, lineHeight: 1.35 }}>{String(e.description || g.description).slice(0, 900)}</div></PanelSectionRow>}
      {!!((e.developers || []).length || (e.publishers || []).length || (e.genres || []).length || e.release_date) && <PanelSectionRow><div style={{ fontSize:FS_META }}>{(e.developers || []).join(', ')}{(e.developers || []).length && (e.publishers || []).length ? ' · ' : ''}{(e.publishers || []).join(', ')}{((e.developers || []).length || (e.publishers || []).length) && (e.genres || []).length ? ' · ' : ''}{(e.genres || []).join(' · ')}{e.release_date ? ` · ${e.release_date}` : ''}{e.metadata_source === 'source' ? tr(' · métadonnées source',' · source metadata') : ''}</div></PanelSectionRow>}
    </PanelSection>
    {diag?.ok&&<PanelSection title={tr('Installation / fichiers','Install / files')}>
      <PanelSectionRow><div style={{fontSize:FS_META,lineHeight:1.45,wordBreak:'break-word'}}>
        <div><b>{tr('État','State')}</b> · {installJob.status||(!installGame.installed?tr('aucune installation suivie','no tracked install'):tr('installé','installed'))}{installJob.operation?` · ${installJob.operation}`:''}{installJob.last_stage?` · ${installJob.last_stage}`:''}</div>
        {!!installJob.staging_dir&&<div><b>Staging</b> · {installJob.staging_dir}</div>}
        {!!installJob.content_path&&<div><b>{tr('Archive / contenu','Archive / content')}</b> · {installJob.content_path}</div>}
        {!!installJob.library_root&&<div><b>{tr('Bibliothèque','Library')}</b> · {installJob.library_root}</div>}
        {!!installJob.work_root&&<div><b>{tr('Temporaire du Catalogue','Catalog temporary')}</b> · {installJob.work_root}</div>}
        {!!installJob.installer_created_dir&&<div><b>{tr('Dossier créé par l’installateur','Folder created by the installer')}</b> · {installJob.installer_created_dir}</div>}
        {!!installJob.extracted_root&&<div><b>{tr('Extrait / installé vers','Extracted / installed to')}</b> · {installJob.extracted_root}</div>}
        {!!installJob.destination&&<div><b>{tr('Destination résolue','Resolved destination')}</b> · {installJob.destination}</div>}
        {!!installGame.install_dir&&<div><b>{tr('Destination finale','Final destination')}</b> · {installGame.install_dir}</div>}
        {!!installGame.executable&&<div><b>{tr('Lanceur','Launcher')}</b> · {installGame.executable}{installGame.runner?` · ${installGame.runner}`:''}</div>}
        {!!installJob.error&&<div style={{marginTop:4}}><b>{tr('Dernière erreur','Last error')}</b> · {installJob.error}</div>}
      </div></PanelSectionRow>
      {installTrace.length>0&&<PanelSectionRow><div style={{fontSize:FS_META,lineHeight:1.4,wordBreak:'break-word',maxHeight:260,overflow:'hidden'}}>
        <b>{tr('Trace installation récente','Recent install trace')}</b>
        {installTrace.slice(-12).map((row:any,idx:number)=><div key={`${row.ts||0}-${idx}`} style={{opacity:.76,marginTop:2}}>
          {row.stage||'install'}{row.message?` · ${row.message}`:''}
          {row.archive?tr(' · archive : ',' · archive: ')+row.archive:''}{row.temp_dir?tr(' · dossier temporaire : ',' · temporary folder: ')+row.temp_dir:''}
          {row.extracted_to?tr(' · extrait dans : ',' · extracted to: ')+row.extracted_to:''}{row.installer_created_dir?tr(' · créé : ',' · created: ')+row.installer_created_dir:''}{row.library_root?tr(' · bibliothèque : ',' · library: ')+row.library_root:''}{row.source?tr(' · source : ',' · source: ')+row.source:''}
          {row.destination?tr(' · destination : ',' · destination: ')+row.destination:''}{row.launcher?tr(' · programme : ',' · program: ')+row.launcher:''}
          {row.engine?tr(' · moteur : ',' · engine: ')+row.engine:''}{row.error?tr(' · erreur : ',' · error: ')+row.error:''}
        </div>)}
      </div></PanelSectionRow>}
      {!!installDiag?.move&&<PanelSectionRow><div style={{fontSize:FS_META,lineHeight:1.4,wordBreak:'break-word'}}><b>{tr('Déplacement en cours','Moving')}</b> · {installDiag.move.phase||'—'} · {installDiag.move.source||'—'} → {installDiag.move.dest||'—'} · {Number(installDiag.move.progress||0)}{tr(' %','%')}</div></PanelSectionRow>}
    </PanelSection>}
    {ach.length > 0 && <PanelSection title={`${tr('Succès','Achievements')} (${ach.filter((a: any) => a.unlocked).length}/${ach.length})`}>
      {ach.slice(0, 5).map((a: any) => <PanelSectionRow key={a.id}><div style={{ fontSize:FS_META }}><b>{a.unlocked ? <FaCheckCircle aria-hidden="true" style={{ color: gx.ok, marginRight: 6 }} /> : <FaRegCircle aria-hidden="true" style={{ opacity: .6, marginRight: 6 }} />}{a.name}</b>{a.description && <div style={{ opacity: .6 }}>{a.description}</div>}</div></PanelSectionRow>)}
      {ach.length > 5 && <PanelSectionRow><span style={{ fontSize:FS_META, opacity: .6 }}>+ {ach.length - 5} {tr('autres','more')}</span></PanelSectionRow>}
    </PanelSection>}
    {caps.dlc && <PanelSection title="DLC">
      <PanelSectionRow><ButtonItem onClick={x.loadDlcs}><FaPuzzlePiece /> {tr('Charger les DLC GOG','Load the GOG DLC')}</ButtonItem></PanelSectionRow>
      {x.dlcs.map((d: any) => <PanelSectionRow key={d.id}><ButtonItem layout="below" description={d.version || ''} onClick={() => x.toggle(String(d.id))}>{x.selected.includes(String(d.id)) ? <FaCheckCircle aria-hidden="true" style={{ marginRight: 6 }} /> : <FaRegCircle aria-hidden="true" style={{ opacity: .6, marginRight: 6 }} />}{d.title}</ButtonItem></PanelSectionRow>)}
      {g.installed && x.dlcs.length > 0 && <PanelSectionRow><ButtonItem onClick={x.applyDlcs}>{tr('Appliquer aux fichiers installés','Apply to the installed files')}</ButtonItem></PanelSectionRow>}
    </PanelSection>}
    {caps.cloud && g.installed && <PanelSection title={tr('Sauvegardes GOG Cloud','GOG Cloud saves')}>
      <PanelSectionRow><ButtonItem layout="below" description={x.savePath || tr('Aucun dossier sélectionné','No folder selected')} onClick={x.chooseSavePath}>{tr('Choisir le dossier de sauvegardes…','Choose the saves folder…')}</ButtonItem></PanelSectionRow>
      <PanelSectionRow><ButtonItem onClick={x.saveCloudPath}>{tr('Enregistrer le chemin','Save the path')}</ButtonItem></PanelSectionRow>
      <PanelSectionRow><ButtonItem onClick={() => x.cloud('pull')}><FaCloud /> {tr('Forcer téléchargement Cloud → local','Force download Cloud → local')}</ButtonItem></PanelSectionRow>
      <PanelSectionRow><ButtonItem onClick={() => x.cloud('push')}><FaCloud /> {tr('Forcer envoi local → Cloud','Force upload local → Cloud')}</ButtonItem></PanelSectionRow>
    </PanelSection>}
    {x.busy && <div style={{ fontSize:FS_META, opacity: .7 }}>{x.busy}</div>}
    {x.msg && <div style={{ fontSize:FS_META, marginTop: 4 }}>{x.msg}</div>}
  </div>;
}
