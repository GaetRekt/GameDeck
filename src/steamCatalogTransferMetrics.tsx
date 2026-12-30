import { U, num } from './core/sizeUnits';
import {installationMessage} from './core/installationProgress';
import {transferMetricStyle} from './steamCatalogStyles';
import {formatTransferSpeed,formatTransferEta,extractionWorkLabel,installerActivityLabel,transferPayloadBytes} from './core/transferUx';
import { tr } from './core/i18n';

/** Detailed game-page metrics, sharing payload/activity semantics with Steam downloads. */
export function CatalogTransferMetrics({transfer}:{transfer:any}){
  const payload=transferPayloadBytes(transfer);
  const installEta=String(transfer.install_eta||'').trim()||formatTransferEta(transfer.install_eta_seconds);
  return transfer.status === 'installing' ? <div style={transferMetricStyle}>
            {installerActivityLabel(transfer)&&<span>{installerActivityLabel(transfer)}</span>}<span>{installationMessage(transfer)||(String(transfer.install_stage||'')==='overlay'?tr('Application de la mise à jour','Applying the update'):String(transfer.install_stage||'')==='extract'?tr('Extraction en cours','Extracting'):tr('Installation en cours','Installing'))}</span>{extractionWorkLabel(transfer)&&<span>{extractionWorkLabel(transfer)}</span>}
            {String(transfer.install_stage||'')==='extract'&&formatTransferSpeed(transfer.install_speed)?<span>Extraction {formatTransferSpeed(transfer.install_speed)}</span>:null}
            {installEta ? <span>{tr('Restant','Left')} ~{installEta}</span> : null}
            {Number(transfer.install_total||0)>0 ? <span>{tr('Cible','Target')} {num(Number(transfer.install_total)/1024**3,1)} {U[3]}</span> : null}
            {Number(transfer.install_elapsed||0)>0 ? <span>{tr('Écoulé','Elapsed')} {formatTransferEta(transfer.install_elapsed)}</span> : null}
          </div> : <div style={transferMetricStyle}>
            <span>{transfer.state || transfer.status}</span><span>↓ {num(Number(transfer.dlspeed||0)/1024/1024,1)} {U[2]}/s</span>
            {transfer.eta && Number(transfer.eta)<8640000 ? <span>{tr(`reste ${Math.ceil(Number(transfer.eta)/60)} min`,`${Math.ceil(Number(transfer.eta)/60)} min left`)}</span> : null}
            {transfer?.type!=='direct' && Number.isFinite(Number(transfer.num_seeds)) ? <span>seeds {Number(transfer.num_seeds)}</span> : null}
            {transfer?.type!=='direct' && Number.isFinite(Number(transfer.num_leechs)) ? <span>peers {Number(transfer.num_leechs)}</span> : null}
            {payload.total>0 ? <span>{num(payload.done/1024**3,1)} / {num(payload.total/1024**3,1)} {U[3]}</span> : null}
            {Number(transfer.availability||0)>0 ? <span>{tr('Dispo','Availability')} {Number(transfer.availability).toFixed(2)}</span> : null}
          </div>;
}
