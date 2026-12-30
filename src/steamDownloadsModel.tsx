import { U, num } from './core/sizeUnits';
import React from 'react';
import { InstallationProgress, installationPercent, installationMessage, QUEUED_NOTE, queuedByClient } from './core/installationProgress';
import { FaPause, FaPlay, FaWrench, FaGamepad } from 'react-icons/fa';
import { steamPhase } from './steamLike';
import { noSourceNote, actionableTransferError, transferDiagnosticSummary, extractionWorkLabel, installerWrittenLabel, installerActivityLabel, transferPayloadBytes, waitingForHoster, waitingForTorrentPeers, waitsForRoom } from './core/transferUx';
import { heldView, transferHeld, transferIndeterminate } from './core/transferProgressState';
import { SearchArtworkImage } from './core/searchArtworkImage';
import { tr } from './core/i18n'; import { versionDate } from './steamCatalogNativeHeadingText';

export type Transfer={
  id:string; kind?:string; title?:string; catalog_id?:string; steam_appid?:number;
  store_appid?:number; catalog_installed?:boolean; version?:string; installed_version?:string; origin_source?:string; completed_at?:number; installed_game_id?:string;
  auto_install_requested?:boolean; auto_install_attempted_at?:number; auto_install_starting?:boolean;
  status?:string; state?:string; progress?:number; progress_indeterminate?:boolean; install_progress?:number; install_kind?:string; install_progress_indeterminate?:boolean;
  dlspeed?:number; upspeed?:number; eta?:number; size?:number; downloaded?:number; type?:string; hash?:string;
  num_seeds?:number; num_leechs?:number; availability?:number; update_mode?:boolean; automatic_update?:boolean; from_version?:string; update_from_version?:string; rollback_kept?:boolean;
  update_version?:string; payload_title?:string; identity_mismatch?:boolean; artwork?:Record<string,string>; error?:string;
  waiting_network?:boolean; qbit_silent?:boolean; install_message?:string; room_need?:number; room_free?:number; debrid_check?:string; method_note?:string; install_eta?:string; install_eta_seconds?:number; install_speed?:number; install_elapsed?:number; install_stage?:string;
  install_activity?:{available?:boolean;interval_ms?:number;cpu_percent?:number;write_bytes?:number;write_chars?:number;truncated?:boolean}; install_bytes_done?:number; install_bytes_total?:number;
};
export type Feed={ok?:boolean;items?:Transfer[];completed?:Transfer[];updates?:Transfer[];completed_count?:number;updates_count?:number;total_speed?:number;total_up?:number;count?:number};
export function downloadGroups(feed:Feed){
  return [
    {label:tr('Transferts et installations','Transfers and installs'),items:feed.items||[]},
    {label:tr('Mises à jour','Updates'),note:Number(feed.updates_count||0)>40?tr('40 affichées sur ','40 shown out of ')+feed.updates_count:undefined,items:feed.updates||[]},
    {label:tr('Terminés','Completed'),note:tr('Session Steam actuelle','Current Steam session')+(Number(feed.completed_count||0)>40?tr(' · 40 dernières sur ',' · last 40 out of ')+feed.completed_count:''),items:feed.completed||[]},
  ];
}

const ACTIVE_TRANSFER_STATES=new Set(['queued','downloading','paused','installing','verifying']);
const DONEISH_STATES=new Set(['ready','needs-selection','awaiting-finalize','installer-launched','torrent-error']);

function fmtBytes(n:number){
  if(!Number.isFinite(n)||n<=0)return `0 ${U[0]}`;
  const units=U;let i=0,v=n;
  while(v>=1024&&i<units.length-1){v/=1024;i++;}
  return `${num(v,v>=100||i===0?0:v>=10?1:2)} ${units[i]}`;
}
export function fmtSpeed(n:number){return `${fmtBytes(n)}/s`;}
export function fmtEta(sec:number){
  if(!Number.isFinite(sec)||sec<=0||sec>=8640000)return '—';
  if(sec<60)return `${Math.ceil(sec)} s`;
  if(sec<3600)return `${Math.ceil(sec/60)} min`;
  return `${Math.floor(sec/3600)} h ${Math.ceil((sec%3600)/60)} min`;
}


export function SpeedGraph({values}:{values:number[]}){
  const w=180,h=28,pad=2;
  const vals=values.length?values:[0];
  const max=Math.max(1,...vals);
  const pts=vals.map((v,i)=>{
    const x=vals.length<=1?0:(i/(vals.length-1))*w;
    const y=h-pad-(v/max)*(h-pad*2);
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  }).join(' ');
  return <svg className="gd-native-spark" viewBox={`0 0 ${w} ${h}`} preserveAspectRatio="none" aria-hidden>
    <polyline points={pts} fill="none" stroke="currentColor" strokeWidth="2.4" vectorEffect="non-scaling-stroke"/>
  </svg>;
}

/** What a GameDeck line says, shared by the line (TransferRow) and Steam's large header (steamDownloadsHero.tsx). */
export function transferFacts(shown:Transfer){const item=heldView(shown);
  const pct=Math.max(0,Math.min(100,item.status==='installing'?Number(item.install_progress||0):Number(item.progress||0)));
  const speed=Number(item.dlspeed||0);
  const isTorrent=(item.kind==='torrent'||item.type==='torrent')&&!item.debrid_check&&!transferHeld(item);   // Asking the debrid service, no peers yet
  const payload=transferPayloadBytes(item);
  const finished=item.kind==='completed',update=item.kind==='update';
  const automatic=item.status==='ready'&&item.auto_install_requested===true&&!item.auto_install_attempted_at,room=waitsForRoom(item);
  const stateLabel=room?tr('En attente de place sur le disque','Waiting for room on the drive'):automatic?tr('Préparation de l’installation','Preparing the install'):finished?finishedState(item):update?tr('Mise à jour disponible','Update available'):waitingForTorrentPeers(item)?tr('En attente de pairs','Waiting for peers'):waitingForHoster(item)?tr('En attente de l’hébergeur','Waiting for the host'):steamPhase(item).label;
  // Once installation starts, qBittorrent has finished its job. Do not keep
  // showing upload/seeds/peers/download bytes: they make extraction look stalled.
  const installing=item.status==='installing',extracting=installing&&String(item.install_stage||'')==='extract';
  const active=['downloading','queued'].includes(String(item.status||''));
  const ready=['ready','needs-selection'].includes(String(item.status)),finalizing=['awaiting-finalize','installer-launched'].includes(String(item.status));
  const unknown=transferIndeterminate(item);
  const installEta=String(item.install_eta||'').trim()||(Number(item.install_eta_seconds||0)>0?fmtEta(Number(item.install_eta_seconds||0)):'');
  const installMessage=installationMessage(item);
  const details=(installing?[
    installerWrittenLabel(item),
    Number(item.install_speed||0)>0&&(extracting||installerWrittenLabel(item))?`${extracting?tr('Extraction','Extracting'):tr('Écriture','Writing')} ${fmtSpeed(Number(item.install_speed||0))}`:'',
    installerActivityLabel(item),
    extractionWorkLabel(item),
    installEta&&!unknown?tr(`Restant ~${installEta}`,`Remaining ~${installEta}`):'',
    Number(item.install_elapsed||0)>0?tr(`Écoulé ${fmtEta(Number(item.install_elapsed||0))}`,`Elapsed ${fmtEta(Number(item.install_elapsed||0))}`):'',
  ]:[
    active&&speed>0?`↓ ${fmtSpeed(speed)}`:'',
    active&&!unknown&&!waitingForTorrentPeers(item)&&fmtEta(Number(item.eta||0))!=='—'?tr(`reste ${fmtEta(Number(item.eta||0))}`,`${fmtEta(Number(item.eta||0))} left`):'',
    active&&isTorrent?`seeds ${Number(item.num_seeds||0)}`:'',
    active&&isTorrent?`peers ${Number(item.num_leechs||0)}`:'',
    payload.total>0?`${fmtBytes(payload.done)} / ${fmtBytes(payload.total)}`:payload.done>0?tr(`${fmtBytes(payload.done)} reçus`,`${fmtBytes(payload.done)} received`):'',
  ]).filter(Boolean).join('  ·  ');
  const line=(installMessage||details||(automatic?tr('Téléchargement terminé · installation automatique en attente','Download complete · automatic install waiting'):ready?tr('Fichiers téléchargés · installation requise','Files downloaded · install required'):finalizing?tr('Confirmation de fin requise','End confirmation required'):installing?tr('Installation en cours','Installing'):tr('En attente','Waiting')))+(installMessage&&details?' · '+details:'');
  const badge=finished||update?'':ready?tr('Fichiers prêts','Files ready'):finalizing?tr('À finaliser','To finalize'):installationPercent(item,pct);
  const sizes=payload.total>0?`${fmtBytes(payload.done)} / ${fmtBytes(payload.total)}`:'';
  return {pct,speed,finished,update,installing,ready,finalizing,stateLabel,line,badge,sizes,track:!finished&&!update};
}

const cx=(...names:(string|undefined|false)[])=>names.filter(Boolean).join(' ');
/** A finished update says it is one, automatic or not, and that the former version is kept to go back to; one that stopped with an error says the game stayed as it was, at its version. */
export const finishedState=(item:Transfer)=>!item.update_mode?tr('Installation terminée','Install complete'):[item.automatic_update?tr('Mise à jour automatique terminée','Automatic update complete'):tr('Mise à jour terminée','Update complete'),item.rollback_kept?tr('version précédente gardée','previous version kept'):''].filter(Boolean).join(' · ');
export const updateNotApplied=(item:Transfer)=>{if(!item.update_mode||!item.error)return '';const v=String(item.update_from_version||item.from_version||'').trim();return v?tr(`Mise à jour non appliquée : le jeu reste en version ${v}.`,`Update not applied: the game stays at version ${v}.`):tr('Mise à jour non appliquée : le jeu reste tel quel.','Update not applied: the game stays as it was.');};
/** A finished line says its size and, when the build is a date, « version du  » — never the group's name
 * nor a raw build (« STEAMRIP · VERSION 296.5968.49.0.0.2.69365 »); they stay on the game's page, under « Détails ». */
export const finishedLine=(item:any)=>{const size=Number(item.size)||0,date=versionDate(item.version);return [size>0?fmtBytes(size):'',date?tr(`version du ${date}`,`version of ${date}`):''].filter(Boolean).join(' · ');};
/** « Nouvelle version disponible du  · 2 Go » — not the group's name and raw builds (the dots read as thousands). */
export const updateLine=(item:any,locale?:string)=>{const size=Number(item.update_size),at=item.update_date?new Date(item.update_date):null,date=at&&Number.isFinite(at.getTime())?tr('du ','of ')+at.toLocaleDateString(locale,{day:'numeric',month:'long',year:'numeric'}):'';return [tr('Nouvelle version disponible','New version available')+(date?' '+date:''),size>0?fmtBytes(size):''].filter(Boolean).join(' · ');};
/** Capsule and text of a line, in the structure (and, when read, the classes) of Steam's own lines; buttons are the caller's. */
export function TransferRow({item,message,locale,skin}:{item:Transfer;message?:string;locale?:string;skin?:Record<string,string>|null}){
  const f=transferFacts(item),{finished,update,installing,ready,finalizing}=f,s=skin||{};
  const summary=finished?finishedLine(item):update?updateLine(item,locale):'';
  const at=item.completed_at?new Date(item.completed_at*1000):null,today=!!at&&at.toDateString()===new Date().toDateString();
  const right=finished?(at?tr('Terminé : ','Completed: ')+(today?tr('aujourd\'hui ','today '):at.toLocaleDateString(locale,{day:'numeric',month:'long'})+' ')+at.toLocaleTimeString(locale,{hour:'2-digit',minute:'2-digit'}):''):update?'':f.badge;
  return <div className="gd-steam-row">
    <div className={cx(s.capsule,'gd-dl-capsule')}><div className="gd-steam-row-art"><div className="gd-steam-placeholder"><FaGamepad aria-hidden="true"/></div><SearchArtworkImage game={item} fill/></div></div>
    <div className={cx(s.text,'gd-dl-text')}>
      <div className={cx(s.textCol,'gd-steam-row-content')}>
        <div className={cx(s.titleLine,'gd-dl-title-line')}><div className={cx(s.titleBox,'gd-steam-row-title')}><b>{item.title||tr('Transfert','Transfer')}</b><small className="gd-dl-mark">{tr('Catalogue','Catalog')}</small></div></div>
        <div className={cx(s.subLine,'gd-dl-sub-line')}><div className={cx(s.sub,'gd-steam-row-state')}>{finished?[f.stateLabel,summary].filter(Boolean).join(' · '):update?summary:f.stateLabel}</div></div>
        {f.track&&<div className="gd-steam-progress-slot" data-gd-transfer-track>{!ready&&!finalizing?<InstallationProgress row={item} value={f.pct}/>:<span className="gd-steam-complete-line" aria-hidden="true"/>}</div>}
        {f.track&&<div className="gd-steam-row-details">{f.line}</div>}
        {!installing && f.speed===0 && !transferHeld(item) && queuedByClient(item.state) && <div className="gd-steam-row-note" data-gd-client-queue>{QUEUED_NOTE}</div>}
        {!installing && f.speed===0 && !transferHeld(item) && ['metaDL','stalledDL'].includes(String(item.state||'')) &&
          <div className="gd-steam-row-note">{tr('Recherche des sources du téléchargement…','Looking for the download’s sources…')}</div>}{!!noSourceNote(item)&&<div className="gd-steam-row-note" data-gd-no-source>{noSourceNote(item)}</div>}{!finished&&!!item.method_note&&<div className="gd-steam-row-note" data-gd-method-note>{String(item.method_note)}</div>}
        {item.identity_mismatch && <div className="gd-steam-row-error">{tr(`Transfert bloqué : le fichier reçu « ${item.payload_title||'inconnu'} » ne correspond pas à « ${item.title||'ce jeu'} ». Annuler ce transfert et actualiser les versions.`,`Transfer blocked: the file received “${item.payload_title||'unknown'}” does not match “${item.title||'this game'}”. Cancel this transfer and refresh the versions.`)}</div>}
        {!!updateNotApplied(item)&&<div className="gd-steam-row-note" data-gd-update-not-applied>{updateNotApplied(item)}</div>}
        {item.error && <><div className="gd-steam-row-error">{actionableTransferError(item.error)}</div>{transferDiagnosticSummary(item)&&<div className="gd-steam-row-note">{transferDiagnosticSummary(item)}</div>}</>}
        {message && !installing && <div className="gd-steam-row-note">{message}</div>}
      </div>
      {!!right&&<div className={cx(s.date,'gd-dl-date')}>{right}</div>}
    </div>
  </div>;
}

type ActionKind='pause'|'resume'|'install'|'finalize'|null;

export function primaryAction(item:Transfer):{kind:ActionKind;label:string;icon:React.ReactNode}|null{
  if(item.identity_mismatch)return null;
  if(!['torrent','direct'].includes(String(item.kind||'')))return null;
  // A direct download is held and taken up again like a torrent.
  if(item.status==='paused')return {kind:'resume',label:tr('Reprendre','Resume'),icon:<FaPlay/>};
  if(['queued','downloading'].includes(String(item.status||''))||(item.kind==='torrent'&&item.status==='verifying'))
    return {kind:'pause',label:'Pause',icon:<FaPause/>};
  if(waitsForRoom(item))return {kind:'install',label:tr('Réessayer','Retry'),icon:<FaWrench/>};
  if(['ready','needs-selection'].includes(String(item.status||'')))
    return {kind:'install',label:item.update_mode?tr('Appliquer la mise à jour','Apply the update'):tr('Continuer l’installation','Continue the install'),icon:<FaWrench/>};
  if(['awaiting-finalize','installer-launched'].includes(String(item.status||'')))
    return {kind:'finalize',label:tr('Finaliser','Finalize'),icon:<FaWrench/>};
  return null;
}

export function canCancel(item:Transfer){
  return ACTIVE_TRANSFER_STATES.has(String(item.status||'')) || DONEISH_STATES.has(String(item.status||''));
}
