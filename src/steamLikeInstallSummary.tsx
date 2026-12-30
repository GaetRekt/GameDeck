import {declaredBonusBadge} from './core/releasePresentationEvidence';
import { FaCalendarAlt, FaDesktop, FaDownload, FaFileAlt, FaGamepad, FaGlobe, FaHdd, FaLink, FaPuzzlePiece, FaTag } from 'react-icons/fa';
import { gib, sourceTransport, sourceCapabilityBadges, sourceFactRows, sourceMetadataState } from './steamLikeMetadata';
import { releaseRequirementLabel } from './core/releaseLanguageEvidence';
import { hypervisorBadges, hypervisorNotice, sourceReadinessLabel, sourceReadinessState } from './steamLikeHypervisor';
import { tr } from './core/i18n';

type Fact={key:string;label:string;value:string;icon:any;tone:string};
const FACT_STYLE:Record<string,{icon:any;tone:string}>={
  transport:{icon:FaDownload,tone:'amber'},client:{icon:FaDesktop,tone:'green'},source:{icon:FaLink,tone:'blue'},version:{icon:FaTag,tone:'amber'},date:{icon:FaCalendarAlt,tone:'red'},
  content:{icon:FaGamepad,tone:'violet'},languages:{icon:FaGlobe,tone:'cyan'},dlc:{icon:FaPuzzlePiece,tone:'purple'},size:{icon:FaHdd,tone:'ice'},release:{icon:FaFileAlt,tone:'indigo'},
};
function facts(source:any,rows:any[]):Fact[]{
  const byKey=new Map(rows.map((row:any)=>[row.key,row]));
  const transport=sourceTransport(source), transportName=source?.requires_resolved_file_listing===true?tr('Obtenu au lancement','Fetched at start'):transport==='torrent'?'Torrent':transport==='direct'?tr('Téléchargement direct','Direct download'):transport==='local'?tr('Local','Local'):tr('À déterminer','To determine');
  // Only what is known is shown; a fact the source does not give is left out.
  const fallback:Record<string,string>={transport:transportName,client:tr('Catalogue','Catalog'),source:tr('Catalogue','Catalog'),release:String(source?.release_store||source?.release_group||'')};
  const labels:Record<string,string>={transport:tr('Téléchargement','Download'),client:'Client',source:'Source',version:'Version',date:'Date',content:tr('Contenu','Content'),languages:tr('Langues','Languages'),dlc:'DLC',size:tr('Taille','Size'),release:tr('Publié par','Released by')};
  return ['source','version','date','content','languages','size','transport','release','dlc'].map((key)=>{const row:any=byKey.get(key);const style=FACT_STYLE[key];return {key,label:row?.label||labels[key]||key,value:String(row?.value||fallback[key]||'').trim(),icon:style.icon,tone:style.tone};}).filter(fact=>fact.value&&!/^(inconnue?s?|non précisée?s?|unknown|not specified)(\s|·|$)/i.test(fact.value));
}

function FactCard({fact}:{fact:Fact}){
  const Icon=fact.icon;
  return <div className="gd-overview-fact" data-tone={fact.tone} data-gd-fact={fact.key}>
    <div className="gd-overview-fact-icon"><Icon/></div>
    <div className="gd-overview-fact-copy"><div className="gd-overview-fact-label">{fact.label}</div><div className="gd-overview-fact-value">{fact.value}</div></div>
  </div>;
}

export function InstallReleaseSummary({ updateMode, installedVersion, need, recommendedNeed, effectiveSrc, steamVersion, part = 'all', compact = false }: any) {
  const state=sourceMetadataState(effectiveSrc);const partial=/partielles|partial/.test(state);
  const decisionFacts=sourceFactRows(effectiveSrc,steamVersion);
  const visibleFacts=facts(effectiveSrc,decisionFacts).filter(fact=>!compact||!['size','transport','release'].includes(fact.key));
  const badges=Array.from(new Set([...sourceCapabilityBadges([effectiveSrc]),...hypervisorBadges(effectiveSrc)]));const hypervisor=hypervisorNotice(effectiveSrc);const readiness=sourceReadinessState(effectiveSrc),readinessLabel=sourceReadinessLabel(effectiveSrc);
  const bonus=declaredBonusBadge(effectiveSrc);if(bonus)badges.push(bonus);
  if(part==='warnings'&&!hypervisor&&!['interactive','broken'].includes(readiness))return null;
  return <div className="gd-install-overview" data-fact-count={visibleFacts.length} data-gd-language-evidence={effectiveSrc?.language_evidence?true:undefined}>
    {['all','facts'].includes(part)&&<div className="gd-overview-grid">{visibleFacts.map((fact)=><FactCard key={fact.key} fact={fact}/>)}</div>}
    {['all','notices','notes'].includes(part)&&<>
    {(badges.length>0 || installedVersion) && <div className="gd-overview-badges">
      {installedVersion&&<span className="gd-overview-badge gd-overview-badge-muted">{tr('Installée · ','Installed · ')}{installedVersion}</span>}
      {badges.map((x)=><span className="gd-overview-badge" key={x}>{x}</span>)}
    </div>}
    {releaseRequirementLabel(effectiveSrc)&&<div className="gd-install-note" data-gd-release-requirements>{tr('Exigences déclarées par la source : ','Requirements declared by the source: ')}{releaseRequirementLabel(effectiveSrc)}{tr(' · compatibilité non vérifiée.',' · compatibility not checked.')}</div>}
    {!updateMode&&recommendedNeed>need&&need>0&&<div className="gd-install-note">{tr(`Espace requis : marge d’extraction conseillée : environ ${gib(recommendedNeed)} au total.`,`Space required: recommended extraction margin of about ${gib(recommendedNeed)} in total.`)}</div>}
    <div className={`gd-install-meta-state${partial?' gd-install-meta-state-warn':''}`}>{state}</div>
    </>}
    {/* What stops or changes the install stays on the main view; the rest is under « Détails techniques » */}
    {['all','notices','warnings'].includes(part)&&<>
    {hypervisor&&<div className="gd-install-warning">{hypervisor}</div>}
    {['interactive','broken'].includes(readiness)&&<div className="gd-install-warning">{readinessLabel}. {readiness==='interactive'?tr('Passer par « QR téléphone », ou choisir une autre méthode.','Use “Phone QR”, or choose another method.'):tr('Choisir une autre méthode automatique si elle est disponible.','Choose another automatic method if there is one.')}</div>}
    </>}
  </div>;
}
