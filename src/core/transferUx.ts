import { U, num } from './sizeUnits';
import { steamPhase } from '../steamLikeVersion';
import { heldView, transferHeld, transferIndeterminate, transferProgressValue } from './transferProgressState';
import { tr } from './i18n';

// Every cancel path deletes GameDeck's staging (cancel_torrent_job(id, true)).
export const TRANSFER_CANCEL_CONFIRM=tr('Arrêter ce transfert et supprimer ses fichiers temporaires du Catalogue ? Un téléchargement interrompu devra être relancé.','Stop this transfer and delete its Catalog temporary files? A stopped download will have to be started again.');

/** A transfer stopped for good, in the same two words everywhere: the button that stops it and the one that keeps it never share a word. */
export const STOP_TRANSFER=tr('Arrêter et supprimer','Stop and delete');
export const KEEP_TRANSFER=tr('Continuer le téléchargement','Keep downloading');

export function transferProgress(row:any):number{
  return transferProgressValue(row) ?? 0;
}

export function formatTransferSpeed(value:any):string{
  const n=Number(value||0);if(!(n>0))return '';
  // The units Steam itself shows in French (« Mo », « Go ») and the decimal comma — « 13.0 GiB » read like another program
  if(n>=1024**3)return `${num(n/1024**3,2)} ${U[3]}/s`;
  if(n>=1024**2)return `${num(n/1024**2,1)} ${U[2]}/s`;
  if(n>=1024)return `${(n/1024).toFixed(0)} ${U[1]}/s`;
  return `${Math.round(n)} ${U[0]}/s`;
}

export function formatTransferBytes(value:any):string{
  const n=Number(value||0);if(!(n>0))return '';
  if(n>=1024**3)return `${num(n/1024**3,n>=10*1024**3?1:2)} ${U[3]}`;
  if(n>=1024**2)return `${num(n/1024**2,1)} ${U[2]}`;
  if(n>=1024)return `${(n/1024).toFixed(0)} ${U[1]}`;
  return `${Math.round(n)} ${U[0]}`;
}

export function formatTransferEta(value:any):string{
  const sec=Number(value||0);if(!(sec>0)||sec>=8640000)return '';
  if(sec<60)return `${Math.ceil(sec)} s`;
  if(sec<3600)return `${Math.ceil(sec/60)} min`;
  const h=Math.floor(sec/3600),m=Math.ceil((sec%3600)/60);return `${h} h${m?` ${m} min`:''}`;
}

/** When a transfer ends, for a line read from afar: « fin vers 14 h 20 », to the five minutes (a second's change of speed must not
 * move it); how long it still takes past twelve hours. '' when unknown. */
export function transferEnd(value:any,now=Date.now()):string{
  const sec=Number(value||0),left=formatTransferEta(sec);if(!left)return '';
  if(sec<60)return tr('presque fini','almost done');
  if(sec>43200)return tr(`reste ~${left}`,`~${left} left`).replace(/ /g,'\u00a0');
  const at=new Date(Math.ceil((now+sec*1000)/300000)*300000),h=at.getHours(),m=String(at.getMinutes()).padStart(2,'0');
  return tr(`fin\u00a0vers\u00a0${h}\u00a0h\u00a0${m}`,`done\u00a0around\u00a0${h%12||12}:${m}\u00a0${h<12?'AM':'PM'}`);
}

/** « 17,6 sur 41,9 Go »: what was received of the whole, in the whole's unit said once; it never breaks. '' when the whole is unknown. */
export function transferAmount(done:number,total:number):string{
  if(!(total>0))return '';
  const p=total>=1024**3?3:2,n=(v:number)=>num(v/1024**p,1).replace(/[.,]0$/,'');
  return tr(`${n(done)} sur ${n(total)} ${U[p]}`,`${n(done)} of ${n(total)} ${U[p]}`).replace(/ /g,'\u00a0');
}

export function waitingForTorrentPeers(row:any):boolean{
  return row?.status==='downloading' && row?.state==='stalledDL'
    && !['direct','http'].includes(String(row?.type||row?.kind||''))
    && Number(row?.dlspeed||0)===0;
}

/** The hoster announced a delay (free quota): the transfer waits for it and will start alone. */
export function waitingForHoster(row:any):boolean{
  return row?.status==='downloading' && Number(row?.hoster_retry_at||0)>0;
}

export function transferPhaseLabel(row:any):string{
  row=heldView(row);
  const status=String(row?.status||'');
  if(status==='complete')return tr('Téléchargé','Downloaded');
  if(status==='cancelled')return tr('Annulé','Cancelled');
  if(status==='error'||status==='failed'||status==='torrent-error')return tr('Erreur','Error');
  if(waitingForTorrentPeers(row))return tr('En attente de pairs','Waiting for peers');
  if(waitingForHoster(row))return tr('En attente de l’hébergeur','Waiting for the host');
  return steamPhase(row).label;
}

/** Payload progress, distinct from qBittorrent's cumulative wire/retransmit counter. */
export function transferPayloadBytes(row:any):{done:number;total:number}{
  const bytes=(value:any)=>Number.isFinite(Number(value))?Math.max(0,Number(value)):0;
  const total=bytes(row?.size),direct=['direct','http'].includes(String(row?.type||row?.kind||''));
  const torrent=!direct&&(row?.type==='torrent'||row?.kind==='torrent'||!!row?.hash);
  const progress=Math.min(100,bytes(row?.progress));
  return {done:torrent&&total?total*progress/100:Math.min(total||Infinity,bytes(row?.downloaded)),total};
}

/** What a setup without a percentage has already put in the game's folder, measured by the backend: the
 * owner saw only « Progression non fournie » for a whole FitGirl unpacking and nothing that moved. */
export function installerWrittenLabel(row:any):string{
  const done=Number(row?.install_bytes_done);
  if(row?.status!=='installing'||row?.install_stage==='extract'||!(done>0))return '';
  return formatTransferBytes(done)+tr(' dans le dossier du jeu',' in the game folder');
}

/** Observed installer activity; neither output size nor an installation percentage. */
export function installerActivityLabel(row:any):string{
  const a=row?.install_activity;
  if(row?.status!=='installing'||!a?.available||!(Number(a.interval_ms)>=1000))return '';
  const cpu=Number(a.cpu_percent),written=Number(a.write_chars);
  const parts=[Number.isFinite(cpu)&&cpu>=0?tr(`CPU ${num(cpu,1)} %`,`CPU ${num(cpu,1)}%`):'',
    Number.isFinite(written)&&written>0?tr('Écritures processus ','Process writes ')+formatTransferBytes(written):''].filter(Boolean);
  return parts.length?`${a.truncated?tr('Activité partielle','Partial activity'):tr('Activité','Activity')} · ${parts.join(' · ')} (${tr('sur','over')} ${num(Number(a.interval_ms)/1000,1)} s)` : '';
}

/** A magnet still asking for its metadata, nothing received — Borderlands 3 showed « Progression non fournie »
 * for two hours and a half without a single source. */
export function searchingTorrentSources(row:any):boolean{
  return row?.status==='downloading' && ['metaDL','forcedMetaDL'].includes(String(row?.state||''))
    && !['direct','http'].includes(String(row?.type||row?.kind||'')) && Number(row?.dlspeed||0)===0 && !(Number(row?.progress)>0);
}

/** What the player reads under a held transfer: it goes on by itself, and nothing received is lost. */
export function heldNote(held:'network'|'downloader'):string{
  return held==='network'?tr('Reprise automatique au retour du réseau. Ce qui est déjà reçu est gardé.','Goes on by itself when the network is back. What was received is kept.')
    :tr('Le Catalogue relance le téléchargeur de torrents. Ce qui est déjà reçu est gardé.','The Catalog is starting the torrent downloader again. What was received is kept.');
}

/** GameDeck found the torrent silent and no other way of this version to take alone: said while nothing arrives. */
export function noSourceNote(row:any):string{
  const held=transferHeld(row);if(held)return heldNote(held);
  if(row?.sources_alone!==true||row?.status!=='downloading'||Number(row?.progress)>0||Number(row?.dlspeed||0)>0)return '';
  return tr('Aucune source pour ce téléchargement depuis plus de 15 min, et cette version n’a pas d’autre méthode : l’arrêter pour choisir une autre version, ou le laisser chercher.','No source for this download for more than 15 min, and this version has no other method: stop it to choose another version, or let it keep searching.');
}

/** The first seconds of a download, nothing received yet: it is getting ready, no percentage is missing. */
const beginning=(row:any):boolean=>['downloading','queued'].includes(String(row?.status||''))&&!(transferPayloadBytes(row).done>0)&&!(Number(row?.dlspeed)>0);

export function transferSummary(row:any):string{
  row=heldView(row);
  const pct=transferProgress(row),indeterminate=transferIndeterminate(row);
  const parts=[transferPhaseLabel(row),...(indeterminate?[searchingTorrentSources(row)?tr('Recherche de sources pour le téléchargement','Looking for sources for the download'):beginning(row)?tr('Préparation…','Getting ready…'):tr('Progression non fournie','Progress not given')]:[tr(`${num(pct,pct%1?1:0)} %`,`${num(pct,pct%1?1:0)}%`)])];
  const installing=String(row?.status||'')==='installing';
  const active=['downloading','queued'].includes(String(row?.status||''));
  const written=installerWrittenLabel(row);if(written)parts.push(written);
  const speed=formatTransferSpeed(installing?row?.install_speed:active?row?.dlspeed:0);if(speed)parts.push(installing?`${row?.install_stage==='extract'?'Extraction':tr('Écriture','Writing')} ${speed}`:`↓ ${speed}`);
  const eta=indeterminate||waitingForTorrentPeers(row)?'':installing?(String(row?.install_eta||'').trim()||formatTransferEta(row?.install_eta_seconds)):active?formatTransferEta(row?.eta):'';if(eta)parts.push(installing?`${tr('Restant','Left')} ~${eta}`:tr(`reste ~${eta}`,`~${eta} left`));
  const {done:completed,total}=transferPayloadBytes(row);
  const downloaded=formatTransferBytes(completed),size=formatTransferBytes(total);if(!installing&&downloaded)parts.push(size?`${downloaded} / ${size}`:downloaded+tr(' reçus',' received'));
  if(installing&&Number(row?.install_elapsed||0)>0)parts.push(tr('Écoulé ','Elapsed ')+formatTransferEta(row.install_elapsed));
  const activity=installerActivityLabel(row);if(activity)parts.push(activity);
  const extracted=extractionWorkLabel(row);if(extracted)parts.push(extracted);
  const removed=oldFilesLabel(row);if(removed)parts.push(removed);
  return parts.join(' · ');
}

/** What an update took away of the previous version, said once it is done: a folder that got lighter without a word
 * worries even when everything is right (the count was recorded and never shown). */
export function oldFilesLabel(row:any):string{
  const n=Math.floor(Number(row?.update_removed_files)||0);if(n<=0||String(row?.status||'')!=='installed')return '';
  const size=formatTransferBytes(Number(row?.update_removed_bytes)||0);
  return tr(`${n} fichier${n>1?'s':''} de l’ancienne version retiré${n>1?'s':''}`,`${n} file${n>1?'s':''} of the old version removed`)+(size?` (${size})`:'');
}
/** The text of a transfer's end-of-work notification: a finished update adds what it took away; a failure adds nothing. */
export function finishedTransferBody(base:string,row:any,bad:boolean):string{
  const removed=bad?'':oldFilesLabel(row);
  return removed?`${base} · ${removed}`:base;
}

/** Decoded bytes processed by ZIP/TAR, never torrent download or guessed disk output. */
export function extractionWorkLabel(row:any):string{
  if(row?.status!=='installing'||row?.install_stage!=='extract'||!(Number(row?.install_bytes_total)>0))return '';
  const total=Number(row.install_bytes_total),done=Math.max(0,Math.min(total,Number(row.install_bytes_done)||0));
  return `${formatTransferBytes(done)||`0 ${U[0]}`} / ${formatTransferBytes(total)}`+tr(' traités',' processed');
}

/** A line set aside because its archive did not fit on the disk: it starts again by itself once the room is there, and
 * its button says « Réessayer » — what it does is the same as for a failed one. */
export function waitsForRoom(row:any):boolean{return Number(row?.room_need)>0&&String(row?.status||'')==='ready';}

export function transferPrimaryLabel(row:any):string{
  const status=String(row?.status||'');
  if(waitsForRoom(row))return tr('Réessayer l’installation','Retry the install');
  if(status==='ready'||status==='needs-selection')return row?.update_mode?tr('Appliquer la mise à jour','Apply the update'):tr('Continuer l’installation','Continue the install');
  if(status==='awaiting-finalize'||status==='installer-launched')return tr('Finaliser l’installation','Finalize the install');
  if(status==='error'||status==='failed'||status==='torrent-error')return tr('Voir l’erreur / Réessayer','See the error / Retry');
  return tr('Voir le téléchargement','View the download');
}


export function transferDiagnosticSummary(row:any):string{
  if(!row)return '';
  const bits:string[]=[];
  const engine=String(row?.transport_engine||row?.transport_fallback||'').trim();
  if(engine)bits.push(engine==='urllib'?'HTTP GameDeck':engine==='aria2'?'aria2':engine);
  const url=String(row?.resolved_url||row?.attempt_url||'').trim();
  if(url){
    try{const u=new URL(url);bits.push(`${u.host}${u.pathname==='/'?'':u.pathname}`.slice(0,110));}
    catch{bits.push(url.slice(0,110));}
  }
  if(row?.http_status!==undefined&&row?.http_status!==null&&String(row.http_status)!=='')bits.push(`HTTP ${row.http_status}`);
  if(row?.aria_exit_code!==undefined&&row?.aria_exit_code!==null&&String(row.aria_exit_code)!=='')bits.push(`aria2 ${row.aria_exit_code}${row?.aria_exit_reason?` · ${row.aria_exit_reason}`:''}`);
  const kind=String(row?.failure_kind||'').trim();if(kind)bits.push(kind);
  const detail=String(row?.failure_detail||'').trim();if(detail&&!bits.join(' ').includes(detail))bits.push(detail.slice(0,160));
  return bits.join(' · ').slice(0,320);
}

export function actionableTransferError(value:any):string{
  const raw=String(value||'').trim();if(!raw)return '';
  const low=raw.toLowerCase();
  if(/interactive_required|captcha|anti.bot|connexion requise|login required/.test(low))return raw.slice(0,500);
  if(/no space|enospc|espace insuffisant|not enough space|disk full/.test(low))return tr('Espace insuffisant · choisir un autre disque ou libérer de la place','Not enough space · choose another drive or free some space');
  if(/\b(401|403)\b|unauthor|forbidden|expired|\btoken\b|cookie/.test(low))return tr('Accès refusé par l’hébergeur ou lien expiré · relancer depuis la fiche du jeu, ou choisir une autre méthode','Access refused by the host or link expired · start again from the game page, or choose another method');
  if(/timeout|timed out|network|\bdns\b|could not resolve host|name or service not known|temporary failure in name resolution|connection|connexion/.test(low))return tr('Connexion indisponible · vérifier le réseau puis réessayer','Connection unavailable · check the network, then try again');
  if(/aria2c exited 28|aria2.*option|bad option|unrecognized option/.test(low))return tr('aria2 a refusé sa configuration · le Catalogue basculera sur son moteur HTTP au prochain essai','aria2 refused its setup · the Catalog will switch to its HTTP engine on the next try');
  if(/page web au lieu du fichier|web page instead of the file|text\/html|xhtml/.test(low))return tr('L’hébergeur renvoie une page web au lieu du fichier · choisir une autre méthode ou une version Torrent','The host sends a web page instead of the file · choose another method or a Torrent version');
  if(/qbittorrent|webui|torrent/.test(low)&&/error|failed|refused|unavailable/.test(low))return tr('Le téléchargeur de torrents ne répond pas · voir Paramètres › Téléchargements','The torrent downloader does not answer · open Settings › Downloads');
  if(/archive|rar|zip|7z|crc|corrupt|damaged/.test(low))return tr('Archive invalide ou incomplète · vérifier les fichiers puis réessayer','Invalid or incomplete archive · check the files, then try again');
  // a server's bare number, said in words (« HTTP 502 », « HTTP Error 404: Not Found »)
  const code=Number(/^(?:error: ?)?http(?: error)?[ :]*(\d{3})\b/.exec(low)?.[1]||0);
  if(code===404||code===410)return tr('Fichier retiré par l’hébergeur · choisir une autre méthode','File removed by the host · choose another method');
  if(code>=500||code===429)return tr('L’hébergeur ne répond pas pour le moment · réessayer plus tard, ou choisir une autre méthode','The host is not answering for now · try again later, or choose another method');
  return raw.slice(0,220);
}
