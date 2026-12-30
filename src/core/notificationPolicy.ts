import { tr } from './i18n'; export const TOAST_DEDUPE_MS = 8000;

export type NotificationSeverity='info'|'success'|'warning'|'error';
export type NotificationCode='download-complete'|'download-error'|'torrent-complete'|'torrent-error'|'install-complete'|'install-error'|'install-choice'|'availability'|'game-update'|'game-updates'|'activity-summary'|'legacy';
export type NotificationEvent={
  code:NotificationCode; title:string; body:string; severity:NotificationSeverity;
  critical?:boolean; dedupeKey?:string; persistKey?:string; persistTtl?:number; artwork?:Record<string,unknown>; level?:'info'|'action'|'error';
};

export function toastSignature(title: unknown, body: unknown) {
  return `${String(title || '').trim()}\n${String(body || '').trim()}`.slice(0, 600);
}

export function notificationEvent(code:NotificationCode,payload:any={}):NotificationEvent{
  const built=buildNotificationEvent(code,payload),event={...built,level:(built.severity==='error'||built.critical?'error':code==='install-complete'||code==='install-choice'?'action':'info') as NotificationEvent['level']};  // charter v2: the console's queue turns it into a sound
  return !['legacy','game-updates','activity-summary'].includes(event.code)&&payload?.artwork&&typeof payload.artwork==='object'&&!Array.isArray(payload.artwork)?{...event,artwork:payload.artwork}:event;
}
function buildNotificationEvent(code:NotificationCode,payload:any={}):NotificationEvent{
  const game=String(payload?.title||payload?.game||tr('Jeu','Game')).trim()||tr('Jeu','Game'),error=String(payload?.error||'').trim().slice(0,160);
  switch(code){
    case 'download-complete': return {code,title:tr('Téléchargement terminé','Download complete'),body:String(payload?.body||game),severity:'success',dedupeKey:`download-complete|${payload?.id||game}`};
    case 'download-error': return {code,title:tr('Téléchargement en erreur','Download error'),body:String(payload?.body||`${game}${error?' · '+error:''}`),severity:'error',dedupeKey:`download-error|${payload?.id||game}|${error}`};
    case 'torrent-complete': return {code,title:tr('Téléchargement terminé','Download complete'),body:String(payload?.body||game),severity:'success',dedupeKey:`torrent-complete|${payload?.id||game}`};
    case 'torrent-error': return {code,title:tr('Téléchargement en erreur','Download error'),body:String(payload?.body||`${game}${error?' · '+error:''}`),severity:'error',dedupeKey:`torrent-error|${payload?.id||game}|${error}`};
    case 'install-complete': return {code,title:tr('Installation terminée','Install complete'),body:String(payload?.body||game),severity:'success',dedupeKey:`install-complete|${payload?.id||game}`,persistKey:`install-complete|${payload?.id||game}`,persistTtl:30*24*60*60*1000};  // Once per job, a reload or a status flip never says it again
    case 'install-error': return {code,title:tr('Installation non terminée','Install not finished'),body:String(payload?.body||`${game}${error?' · '+error:''}`),severity:'error',dedupeKey:`install-error|${payload?.id||game}|${error}`};
    case 'install-choice': return {code,title:tr('Installation : un choix à faire','Install: a choice is waiting for you'),body:tr(`${String(payload?.body||game)} · choisir le programme du jeu dans Téléchargements`,`${String(payload?.body||game)} · choose the game’s program in Downloads`),severity:'warning',dedupeKey:`install-choice|${payload?.id||game}`};
    case 'availability': return {code,title:tr('Disponible dans le Catalogue','Available in the Catalog'),body:String(payload?.body||game),severity:'info',dedupeKey:`availability|${payload?.catalog_id||payload?.steam_appid||game}`,persistKey:`availability|${payload?.catalog_id||payload?.steam_appid||game}`,persistTtl:24*60*60*1000};
    case 'game-update': {
      // No build number in a notification (« 15562829 → 15571340 » is nothing a person reads): the game, and
      // the new version only when it is a version people write (« 1.4.2 », « v2.0 »); the numbers stay in the game's « Détails ».
      const readable=(v:unknown)=>{const s=String(v||'').trim();return /^v?\d{1,3}(\.\d{1,4}){1,3}[a-z]?$/i.test(s)?s:'';};
      const fresh=readable(payload?.version);
      const body=fresh?tr(`${game} · version ${fresh}`,`${game} · version ${fresh}`):game;
      const sig=`${payload?.catalog_id||game}|${payload?.version||''}|${payload?.provider||''}|${payload?.source_id||''}`;
      return {code,title:tr('Mise à jour disponible','Update available'),body,severity:'info',dedupeKey:`game-update|${sig}`,persistKey:`game-update|${sig}`,persistTtl:7*24*60*60*1000};
    }
    case 'game-updates': return {code,title:tr('Mises à jour disponibles','Updates available'),body:String(payload?.body||tr(`${Number(payload?.count||0)} jeux ont une version plus récente · voir Bibliothèque › Mises à jour`,`${Number(payload?.count||0)} games have a newer version · open Library › Updates`)),severity:'info',dedupeKey:`game-updates|${payload?.signature||payload?.count||0}`};
    case 'activity-summary': return {code,title:tr('Catalogue · activité','Catalog · activity'),body:String(payload?.body||''),severity:'info',dedupeKey:`activity-summary|${payload?.body||''}`};
    default:return {code:'legacy',title:String(payload?.title||tr('Catalogue','Catalog')),body:String(payload?.body||''),severity:payload?.severity||'info',critical:!!payload?.critical};
  }
}

export function notificationKey(event:NotificationEvent){
  return String(event.dedupeKey||`${event.code}|${toastSignature(event.title,event.body)}`).slice(0,800);
}

export function isManagedDirectChild(download: any, jobs: any[]) {
  const id = String(download?.id || '');
  const target = String(download?.target || '').replace(/\\/g, '/');
  for (const job of jobs || []) {
    if (String(job?.type || '') !== 'direct') continue;
    if (id && String(job?.current_download_id || '') === id) return true;
    const root = String(job?.save_path || '').replace(/\\/g, '/').replace(/\/+$/, '');
    if (root && target && (target === root || target.startsWith(root + '/'))) return true;
  }
  return false;
}

export function transferToastBody(row: any, fallback: string = tr('Catalogue','Catalog'), includeError = false) {
  const title = String(row?.title || row?.target || fallback).trim() || fallback;
  const error = includeError ? String(row?.error || '').trim() : '';
  return error ? `${title} · ${error.slice(0, 160)}` : title;
}
