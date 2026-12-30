import type { NotificationCode } from './notificationPolicy';

const INSTALL_PHASES=new Set(['installing','needs-selection','awaiting-finalize','installer-launched']);

/**
 * Notification for one GameDeck pipeline job (torrent/direct) status change.
 * A job going back to ``ready`` after an install attempt (7-Zip/YSI failure, or an
 * install interrupted by a Decky restart and recovered as « relance Continuer
 * l'installation ») used to be announced as « Téléchargement terminé ». It is an
 * installation that still needs the user, so it is reported as such, with its error.
 *
 * A job that stops on the choice of the game's program said nothing at all (Call of Duty 4 stayed at 100 % until someone opened the downloads and chose between two programs). Its
 * notification names the game first, then what is asked: about thirty-five characters of the body are shown.
 */
export function transferJobNotification(prev:string|undefined,x:any):{code:NotificationCode;bad:boolean}|null{
  const state=String(x?.status||'');
  if(!prev||prev===state||!['ready','needs-selection','installed','torrent-error','error','failed'].includes(state))return null;
  if(state==='needs-selection')return {code:'install-choice',bad:false};
  const direct=x?.type==='direct';
  if(['torrent-error','error','failed'].includes(state))return {code:direct?'download-error':'torrent-error',bad:true};
  if(state==='installed')return {code:'install-complete',bad:false};
  if(INSTALL_PHASES.has(String(prev))||(String(x?.error||'').trim()&&!['queued','downloading','paused'].includes(String(prev))))return {code:'install-error',bad:true};
  return {code:direct?'download-complete':'torrent-complete',bad:false};
}
