import {declaredMethodSize, releaseRunsOnLabel} from './core/releasePresentationEvidence';
import { FaDesktop, FaDownload, FaHdd } from 'react-icons/fa';
import { gib } from './steamLikeMetadata';
import { tr } from './core/i18n';

/** Display announced sizes only; never turn compressed bytes into an invented installed size. What the player
 * reads before « Installer » — the download, the size once extracted when the source gives it, and the drive the game
 * goes to with its free space, and what it runs on (« Linux », or « Windows · Proton »); a fact the source does not give is
 * left out. */
export function InstallPreparationPlan({ source, downloadBytes, drive = null, short = false }: { source:any;downloadBytes:number;drive?:any;short?:boolean }) {
  const declared=declaredMethodSize(source);const displayedBytes=declared?.bytes??downloadBytes;
  const knownDownload=Number.isSafeInteger(displayedBytes)&&displayedBytes>0&&displayedBytes<16*1024**4;
  const raw=source?.installer_hints?.sizes?.unpackedBytes;
  const runsOn=releaseRunsOnLabel(source);
  const unpacked=typeof raw==='number'&&Number.isSafeInteger(raw)&&raw>0&&raw<16*1024**4?raw:0;
  return <div className="gd-preparation-plan" role="group" aria-label={tr('Volumes de l’installation','Install sizes')}>
    <div className="gd-preparation-volume"><FaDownload aria-hidden="true"/><div><span>{tr('À télécharger','To download')}</span><strong data-gd-size-known={knownDownload}>{knownDownload?(declared?.approximate?'≈ ':'')+gib(displayedBytes):tr('Taille non fournie','Size not given')}</strong></div></div>
    {!!unpacked&&<div className="gd-preparation-volume"><FaHdd aria-hidden="true"/><div><span>{tr('Une fois installé','Once installed')}</span><strong data-gd-size-known="true">{gib(unpacked)}</strong></div></div>}
    {runsOn&&<div className="gd-preparation-volume" data-gd-plan-platform><FaDesktop aria-hidden="true"/><div><span>{tr('Plateforme','Platform')}</span><strong>{runsOn}</strong></div></div>}
    {drive&&<div className="gd-preparation-volume" data-gd-plan-drive data-short={short||undefined}><FaHdd aria-hidden="true"/><div><span>{drive.label||tr('Disque','Drive')}</span><strong>{tr(`${gib(drive.free)} libres`,`${gib(drive.free)} free`)}</strong></div></div>}
  </div>;
}
