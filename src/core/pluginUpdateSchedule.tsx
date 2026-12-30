import {useSteamLocale} from './useSteamLocale';
import {Focusable} from '@decky/ui';
import {controllerReaderScroll} from './controllerReaderScroll';
import {tr} from './i18n';

/** Display scheduler timestamps in the Steam client's locale, not CEF's default. */
export function PluginUpdateSchedule({status}: {status:any}) {
  const locale=useSteamLocale();
  const stamp=(value:any)=>{
    const seconds=Number(value),date=new Date(seconds*1000);
    return seconds>0&&Number.isFinite(date.getTime())?date.toLocaleString(locale):'';
  };
  const interval=Number(status?.check_interval||21600);
  const hours=Math.round((Number.isFinite(interval)&&interval>0?interval:21600)/3600);
  const last=stamp(status?.last_check),next=stamp(status?.next_check);
  return <>
    <style>{'[data-gd-update-schedule].gpfocus{box-shadow:inset 0 0 0 3px var(--cx-accent,currentColor);outline:none}'}</style>
    <Focusable data-gd-update-schedule tabIndex={0} role="group" aria-label={tr('État et horaires des mises à jour','Update status and schedule')} onActivate={()=>{}}
      onButtonDown={controllerReaderScroll} onFocus={(event:any)=>{try{event.currentTarget?.scrollIntoView?.({block:'nearest'});}catch{}}}
      style={{fontSize:'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))',lineHeight:1.5,padding:12,borderRadius:8,boxSizing:'border-box',width:'100%',minWidth:0,maxHeight:'42vh',overflowY:'auto',overflowWrap:'break-word'}}>
      <p style={{margin:'0 0 10px'}}>{tr('Mode du service : ','Service mode: ')}{status?.privileged?tr('mise à jour automatique autorisée','automatic update allowed'):tr('non privilégié','unprivileged')}{tr(' · un rechargement des plugins suffit après une mise à jour.',' · a reload of the plugins is enough after an update.')}{!status?.signed?tr(' · Ajouter la clé de signature du dépôt pour autoriser l’installation automatique.',' · Add the repository’s signing key to allow automatic installs.'):''}</p>
      <div>{tr(`Auto-check réseau : au plus toutes les ${hours} h${last?` · dernière ${last}`:''}${next?` · prochaine au plus tard ${next}`:''}. L’état local (idle / MAJ en attente) est revérifié chaque minute.`,`Network auto-check: at most every ${hours} h${last?` · last ${last}`:''}${next?` · next by ${next}`:''}. The local state (idle / update pending) is rechecked every minute.`)}</div>
    </Focusable>
  </>;
}
