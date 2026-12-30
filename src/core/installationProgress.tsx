import { ProgressBar } from '@decky/ui';
import { transferHeld, transferIndeterminate, transferProgressValue } from './transferProgressState';
import { lang, tr } from './i18n';

export function installationIndeterminate(row:any):boolean {
  return row?.status==='installing'&&transferIndeterminate(row);
}
/** « 37 % » in French, « 37% » in English — never « 37.0% ». */
const percentFormats=new Map<number,Intl.NumberFormat>();
export function formatPercent(value:number,digits=0):string{
  let format=percentFormats.get(digits);
  if(!format){format=new Intl.NumberFormat(lang==='fr'?'fr-FR':'en-US',{style:'percent',maximumFractionDigits:digits});percentFormats.set(digits,format);}
  return format.format(Math.max(0,Math.min(100,Number(value)||0))/100);
}
export function installationPercent(row:any,value:number,digits=0):string {
  return transferIndeterminate(row)?tr('En cours','In progress'):formatPercent(transferProgressValue(row)??Number(value),digits);
}
/** One rendering contract for measured progress and engines without a percentage. */
export function InstallationProgress({row,value}:{row:any;value:number}) {
  if(!transferIndeterminate(row))return <ProgressBar nProgress={transferProgressValue(row)??Math.max(0,Math.min(100,Number(value)||0))}/>;
  return <div data-gd-install-indeterminate role="progressbar" aria-label={tr('Opération en cours, pourcentage non fourni','Operation in progress, no percentage given')} aria-busy="true"
    style={{width:'100%',height:7,borderRadius:4,overflow:'hidden',background:'color-mix(in srgb,currentColor 14%,transparent)'}}>
    {/* The stripes move by a transform of a wider layer (composited), not by repainting the background 60 times a
        second for hours. 102.16 px = four of the stripes' horizontal periods (24 px / sin 110°): the loop has no seam. */}
    <style>{`@keyframes gd-install-active{to{transform:translateX(-102.16px)}}[data-gd-install-indeterminate]>div{animation:gd-install-active 1.8s linear infinite;will-change:transform}@media(prefers-reduced-motion:reduce){[data-gd-install-indeterminate]>div{animation:none}}`}</style>
    <div style={{height:'100%',width:'calc(100% + 104px)',opacity:.55,background:'repeating-linear-gradient(110deg,transparent 0 12px,currentColor 12px 24px)'}}/>
  </div>;
}

/** Percentage is already shown beside the bar; preserve all other engine diagnostics. */
// A step that was under way when the installation stopped is not under way any more
// (« Décompression en cours » stayed beside « Espace insuffisant » once the extraction had been refused).
const UNDER_WAY=/^(Décompression|Préparation automatique de 7-Zip|Traitement de l’archive|Unpacking|Preparing 7-Zip automatically|Processing the archive)/;
export function installationMessage(row:any):string {
  const message=transferHeld(row)?'':String(row?.install_message||'');   // held: its state and its note say it (transferUx)
  if(row?.status!=='installing'&&UNDER_WAY.test(message.trim()))return '';
  return row?.status==='installing'&&row?.install_stage==='extract'&&transferProgressValue(row)!==null&&/^(?:Décompression|Unpacking)\s*·\s*\d+(?:[.,]\d+)?\s*%$/.test(message.trim())?'':message;
}

/** A torrent qBittorrent holds in its own queue (`queuedDL`, nothing received) was
 * shown as « Recherche des métadonnées et des pairs » then « Aucune progression · N min », as if its source were dead.
 * It waits for a free slot: pausing or ending another download starts it. */
export const QUEUED_NOTE = tr('En file d’attente : il démarre quand un autre téléchargement se termine ou est mis en pause.','Queued: it starts when another download ends or is paused.');
export const QUEUED_CHIP = tr('En file d’attente','Queued');
export function queuedByClient(state: unknown): boolean { return String(state || '') === 'queuedDL'; }
