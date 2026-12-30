import { declaredMethodSize } from './core/releasePresentationEvidence';
import { gib, sourceContentLabel, sourceTransport } from './steamLikeMetadata';
import { FaDownload, FaMagnet, FaLink, FaFolderOpen } from 'react-icons/fa';
import { methodCardTitle, methodFilesLabel } from './steamLikeMethodLabels';
import { sourceReadinessLabel } from './steamLikeHypervisor';
import { linkQualityNotice } from './core/linkQualityNotice';
import { tr } from './core/i18n';

export function InstallMethodSummary({method,base}:{method:any;base:string}) {
  const details=[Number(method?.method_file_count||0)>0?methodFilesLabel(method):'',sourceReadinessLabel(method)||tr('Vérification avant téléchargement','Checked before download')].filter(Boolean).join(' · ');
  const quality=linkQualityNotice(method);
  return <div className="gd-install-method-selected"><span className="gd-method-summary-icon"><FaDownload aria-hidden="true"/></span><div><strong>{methodCardTitle(method,base)}</strong><span>{details}</span>{quality&&<span data-gd-link-quality>{quality}</span>}</div></div>;
}

/** Rich labels remain inside Steam's own selector: no nested focus targets or new modal. */
export function InstallMethodOption({source,index,title,advised=''}:{source:any;index:number;title:string;advised?:string}) {
  const declared=declaredMethodSize(source),bytes=declared?.bytes??source?.size_bytes;
  const size=Number.isSafeInteger(bytes)&&bytes>0&&bytes<16*1024**4?(declared?.approximate?'≈ ':'')+gib(bytes):'';
  // Known facts only: an unresolved file list or a missing size adds nothing to the choice.
  const facts=[sourceContentLabel(source),source?.requires_resolved_file_listing===true?'':methodFilesLabel(source),size].filter(Boolean);
  const transport=sourceTransport(source),Icon=transport==='torrent'?FaMagnet:transport==='local'?FaFolderOpen:source?.requires_resolved_file_listing?FaLink:FaDownload;
  return <span className="gd-method-option" data-gd-method-option={index}>
    <span className="gd-method-option-number" aria-hidden="true">{index+1}</span>
    <span className="gd-method-option-copy"><strong><Icon aria-hidden="true"/><span>{title}</span></strong>
      <span className="gd-method-option-facts">{facts.join(' · ')}</span>
      <span className="gd-method-option-readiness">{sourceReadinessLabel(source)||tr('Vérification avant téléchargement','Checked before download')}{source?.gsh_preferred===true?tr(' · Conseillée par la source',' · Advised by the source'):''}{advised&&<b data-gd-method-recommended>{' · '+advised}</b>}</span>
    </span>
  </span>;
}
