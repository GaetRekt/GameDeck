import {declaredBonusRows} from './core/releasePresentationEvidence';
import { InstallTechnicalFacts } from './steamLikeInstallTechnical';
import { installerHintFacts } from './core/installerHintFacts';
import { releaseLanguageRows } from './core/releaseLanguageEvidence';
import { InstallDialogTheme } from './steamLikeInstallTheme';
import { linearRowButton } from './controllerLinearNav';
import { useRef, useState } from 'react';
import { DialogButton, Focusable, ModalRoot } from '@decky/ui';
import { showModalWithFocusReturn } from './core/focusReturn';
import { INSTALL_DIALOG_CSS } from './steamLikeInstallStyles';
import { gib, transportLabel, sourceDateKindLabel, sourceDateLabel, sourceLanguageLabel, readableProviderName, sourceUriRows, sourceHosts, sourceHostingRows, safeHost, sourceMetadataState, triStateLabel, sourceDlcLabel, sourceBonusLabel, sourceContentLabel } from './steamLikeMetadata';
import { hypervisorTechnicalRows, sourceReadinessState, isHypervisorRelease } from './steamLikeHypervisor';
import { useModalControllerNavigation } from './controllerModalNav';
import { tr } from './core/i18n';
export function sourceUsesLibraryRoot(s: any): boolean { return !['local','flatpak'].includes(String(s?.kind || '').toLowerCase()); }
export function sourceTechnicalRows(source:any, known=false):Array<[string,string]> {  // known: without the lines that only say the source gave nothing
  const uris=sourceUriRows(source);const hosts=sourceHosts(source);const pageHost=safeHost(source?.page_url);
  const readiness=sourceReadinessState(source).toUpperCase();
  const contract=Number(source?.download_contract_version||0);const route=String(source?.download_route_reason||'').trim();
  const parts=Array.isArray(source?.parts)?source.parts:Array.isArray(source?.resolver_parts)?source.resolver_parts:[];const mirrorCount=parts.reduce((n:number,p:any)=>n+(Array.isArray(p?.mirrors)?p.mirrors.length:Array.isArray(p?.uris)?Math.max(0,p.uris.length-1):0),0);
  const unknownF=tr('Inconnue','Unknown'),unknownM=tr('Inconnu','Unknown'),notGivenF=tr('Non fournie','Not given'),notGivenM=tr('Non fourni','Not given'),unspecified=tr('Non précisé','Not specified');
  return [
    ['Source', readableProviderName(source)],
    ['Client', 'GameDeck'],
    [tr('Boutique d’origine','Original store'), String(source?.release_store || unknownF)],
    [tr('Groupe / build','Group / build'), String(source?.release_group || unknownM)],
    ['Version', String(source?.version || unknownF)],
    ...installerHintFacts(source),
    [tr('Identité GameSource','GameSource identity'), String(source?.canonical_game_id || notGivenF)],
    [tr('Identifiant de version','Version identifier'), String(source?.release_id || notGivenM)], [tr('Provenance publiée','Published origin'), source?.source_identity ? `${source.source_identity.state==='known'?tr('Vérifiée','Verified'):source.source_identity.state==='conflict'?tr('Conflit','Conflict'):unknownF} · ID ${source.source_identity.published_source_id||tr('non fourni','not given')} · ${tr('catalogue','catalog')} ${String(source.source_identity.configured_origin||tr('inconnu','unknown')).slice(0,12)}` : tr('Non annoncée (source historique)','Not announced (older source)')],
    ...(isHypervisorRelease(source)?hypervisorTechnicalRows(source):[[tr('Variante','Variant'),'Standard']] as Array<[string,string]>),
    ['Binding', source?.identity_match_method ? `${String(source.identity_match_method)} · ${Math.round(Number(source?.identity_confidence||0)*100)}${tr(' %','%')}${source?.identity_ambiguous?tr(' · ambigu',' · ambiguous'):''}` : notGivenM],
    [tr('Contenu','Content'), sourceContentLabel(source)],
    [tr('Rôle GameSource','GameSource role'), String(source?.content_role || unspecified)],
    [tr('Classe identité','Identity class'), String(source?.identity_class || tr('Non précisée','Not specified'))],
    [tr('Raison identité','Identity reason'), String(source?.identity_class_reason || notGivenF)],
    [tr('Jeu de base','Base game'), source?.includes_base_game===true?tr('Inclus','Included'):source?.requires_base_game===true?tr('Requis','Required'):unspecified],
    [tr('Identité jeu de base','Base game identity'), String(source?.base_game_identity || notGivenF)],
    [tr('Identité mod','Mod identity'), String(source?.mod_identity || notGivenF)],
    [tr('Identité auxiliaire','Auxiliary identity'), String(source?.auxiliary_identity || notGivenF)],
    [tr('Composants','Components'), Array.isArray(source?.composite_components)&&source.composite_components.length?source.composite_components.slice(0,8).map((x:any)=>typeof x==='string'?x:String(x?.canonical_title||x?.canonical_game_id||x?.identity||x?.title||'')).filter(Boolean).join(', '):tr('Aucun / non fournis','None / not given')],
    [tr('Taille','Size'), gib(source?.size_bytes) || unknownF],
    [tr('État','State'), sourceMetadataState(source)],
    ['Coop', triStateLabel(source?.coop)],
    [tr('Multijoueur','Multiplayer'), triStateLabel(source?.multiplayer)],
    [tr('Correctif pour jouer en ligne','Patch to play online'), source?.online_fix_available===true?tr('Disponible','Available'):source?.online_fix_available===false?tr('Non','No'):unknownM],
    ...(releaseLanguageRows(source)||[[tr('Langues','Languages'), sourceLanguageLabel(source) || tr('Inconnues','Unknown')]] as Array<[string,string]>),
    [tr('Émulateur Steam','Steam emulator'), String(source?.emulator || tr('Aucun / inconnu','None / unknown'))],
    ['DLC', sourceDlcLabel(source) || unspecified],
    ['Bonus', sourceBonusLabel(source) || unspecified],
    [tr('Plateforme','Platform'), Array.isArray(source?.platforms) && source.platforms.length ? source.platforms.join(', ') : unknownF],
    ['Play via', Array.isArray(source?.play_via) && source.play_via.length ? source.play_via.join(', ') : unknownM],
    [tr('Liste DLC','DLC list'), Array.isArray(source?.dlcs) && source.dlcs.length ? source.dlcs.slice(0,12).join(', ') : notGivenF],
    ...(declaredBonusRows(source)||[[tr('Détail bonus','Bonus details'), Array.isArray(source?.bonuses) && source.bonuses.length ? source.bonuses.slice(0,12).join(', ') : notGivenM]] as Array<[string,string]>),
    [sourceDateKindLabel(source), sourceDateLabel(source) || unknownF],
    [tr('Ajouté au catalogue','Added to the catalog'), String(source?.source_added_at || unknownM)],
    [tr('Date de sortie brute','Raw release date'), String(source?.release_date || unknownF)],
    [tr('Dernière mise à jour','Last update'), String(source?.updated_at || unknownF)],
    [tr('Scrapé le','Scraped on'), String(source?.scraped_at || unknownM)],
    [tr('Méthode','Method'), String(source?.method_label || transportLabel(source) || tr('À déterminer','To determine'))],
    ...(source?.hydra43_uri_groups ? [['Hydra','4.3 · uriGroups'],[tr('Groupes Hydra','Hydra groups'),`${Number(source?.hydra43_group_count||0)} ${(Number(source?.hydra43_group_count||0))>1?tr('groupes','groups'):tr('groupe','group')}`],[tr('Méthodes Hydra complètes','Complete Hydra methods'),`${Number(source?.hydra43_complete_method_count||0)} ${(Number(source?.hydra43_complete_method_count||0))>1?tr('méthodes','methods'):tr('méthode','method')}`]] as Array<[string,string]> : []),
    [tr('Paquet','Package'), source?.package_id?`${String(source.package_id)} · ${String(source?.package_type||tr('type inconnu','unknown type'))}`:String(source?.package_type||'Legacy')],
    [tr('Méthode de la source','Source method'), String(source?.gsh_method_id||source?.gsh_option_id||tr('Legacy / non fournie','Legacy / not given'))+(/^[a-f0-9]{64}$/.test(String(source?.gsh_release_revision||''))?tr(' · révision ',' · revision ')+String(source.gsh_release_revision).slice(0,12):'')],
    [tr('Multipart / miroirs','Multipart / mirrors'), parts.length?`${Array.isArray(source?.resolver_parts)?(parts.length+' '+(parts.length>1?tr('groupes requis','required groups'):tr('groupe requis','required group'))):(parts.length+' '+(parts.length>1?tr('parties obligatoires','required parts'):tr('partie obligatoire','required part')))} · ${mirrorCount} ${mirrorCount>1?tr('miroirs alternatifs','alternative mirrors'):tr('miroir alternatif','alternative mirror')}`:tr('Non / non structuré','No / not structured')],
    [tr('Topologie téléchargement','Download topology'), String(source?.download_package_contract || (source?.hydra43_uri_groups?'hydra-4.3-uri-groups':tr('Legacy / non structurée','Legacy / not structured')))],
    [tr('Contrat téléchargement','Download contract'), contract?tr(`Catalogue en ligne v${contract}`,`Online catalog v${contract}`):tr('Legacy / non fourni','Legacy / not given')],
    [tr('Disponibilité téléchargement','Download readiness'), readiness||tr('Non précisée','Not specified')],
    [tr('Outil du lien','Link tool'), String(source?.resolver||source?.runtime_resolver_type||unspecified)],
    [tr('Routage téléchargement','Download routing'), route||(readiness==='READY'?tr('Téléchargement immédiat','Immediate download'):readiness==='RUNTIME'?tr('Lien obtenu au lancement','Link fetched at start'):readiness==='RESOLVER'?tr('Lien vérifié au choix','Link checked when chosen'):readiness==='INTERACTIVE'?tr('Vérification sur la page de l’hébergeur','Check on the host’s page'):readiness==='BROKEN'?tr('Lien indisponible','Link unavailable'):tr('Automatique / legacy','Automatic / legacy'))],
    [tr('Liens / fichiers','Links / files'), `${Number(source?.method_uri_count || uris.length || 0)} ${(Number(source?.method_uri_count || uris.length || 0))>1?tr('liens','links'):tr('lien','link')} · ${source?.requires_resolved_file_listing===true?tr('nombre de fichiers à déterminer','file count to determine'):((Number(source?.method_file_count || (Array.isArray(source?.parts) ? source.parts.length : uris.length) || 0))+' '+((Number(source?.method_file_count || (Array.isArray(source?.parts) ? source.parts.length : uris.length) || 0))>1?tr('fichiers','files'):tr('fichier','file')))}`],
    ...(sourceHostingRows(source).length?sourceHostingRows(source).map((label,index):[string,string]=>[tr('Lien ','Link ')+(index+1),label]):[[tr('Hôtes','Hosts'),hosts.length?hosts.join(', '):tr('Inconnus','Unknown')]] as Array<[string,string]>),
    [tr('Fiche source','Source page'), pageHost || notGivenF],
  ].filter(([,value]:any)=>!known||!/^(Inconnue?s?|Non (fournie?s?|précisée?s?)|Aucun \/ (inconnu|non fournis)|Non \/ non structuré|Non annoncée \(source historique\)|Legacy( \/ non (fournie?|structurée))?|Unknown|Not (given|specified)|None \/ (unknown|not given)|No \/ not structured|Not announced \(older source\)|Legacy( \/ not (given|structured))?)$/.test(String(value))) as Array<[string,string]>;
}
function SourceDetailsDialog({ closeModal, source, onClosed }: any) {
  const lines=sourceTechnicalRows(source,true);const guide=String(source?.hypervisor_guide_url||source?.launch_requirements?.hypervisor_bypass?.guide_url||'').trim();const safeGuide=guide.startsWith('https://')?guide:'';
  const PAGE_SIZE=12,pageCount=Math.max(1,Math.ceil(lines.length/PAGE_SIZE));
  const [page,setPage]=useState(0),closed=useRef(false);
  const visible=lines.slice(page*PAGE_SIZE,(page+1)*PAGE_SIZE);
  const done=()=>{if(closed.current)return;closed.current=true;try{closeModal?.();}finally{onClosed?.();}};
  const Root:any=ModalRoot,navRef=useRef<HTMLDivElement|null>(null);
  useModalControllerNavigation(navRef);
  return <Root modalClassName="gd-install-modal gd-install-modal-details" bHideCloseIcon closeModal={done} onCancel={done}>
    <style>{INSTALL_DIALOG_CSS}</style>
    <Focusable ref={navRef as any} flow-children="column" className="gd-install-layout gd-install-details-layout">
      <InstallDialogTheme/><div className="gd-install-header"><div className="gd-install-title-wrap"><h2>{tr('Informations techniques','Technical information')}</h2><p>{tr('Détails de la source et de la méthode de téléchargement · page','Details of the source and of the download method · page')} {page+1}/{pageCount}</p></div></div>
      <div className="gd-install-body gd-install-details-body">
        <InstallTechnicalFacts rows={visible} full/>
        <div className="gd-install-muted">{tr('Seules les informations que la source fournit sont listées. Navigation 100 % manette : Précédent / Suivant pour les lire toutes. Les URL complètes et leurs paramètres ne sont jamais affichés ; passkeys, cookies et tokens restent masqués.','Only the information the source gives is listed. 100% controller navigation: use Previous / Next to read it all. Full URLs and their parameters are never shown; passkeys, cookies and tokens stay hidden.')}</div>
      </div>
      <div className="gd-install-footer gd-install-footer-close"><Focusable flow-children="row" onButtonDown={linearRowButton} className="gd-install-details-pager" data-gamedeck-linear-actions="1">
        <DialogButton className="gd-dialog-control" aria-disabled={page<=0||undefined} style={page<=0?{opacity:.45}:undefined} onClick={()=>{if(page>0)setPage((p)=>p-1)}}>{tr('Précédent','Previous')}</DialogButton>
        <DialogButton preferredFocus={pageCount>1} className="gd-dialog-control gd-primary-install" aria-disabled={page+1>=pageCount||undefined} style={page+1>=pageCount?{opacity:.45}:undefined} onClick={()=>{if(page+1<pageCount)setPage((p)=>p+1)}}>{tr('Suivant','Next')}{page+1<pageCount?` · ${page+2}/${pageCount}`:''}</DialogButton>{/* The page it leads to; the current one is in the header */}
        {safeGuide&&<DialogButton className="gd-dialog-control" onClick={()=>{try{window.open(safeGuide,'_blank','noopener,noreferrer')}catch{}}}>{tr('Ouvrir le guide Hypervisor','Open the Hypervisor guide')}</DialogButton>}<DialogButton preferredFocus={pageCount===1} className="gd-dialog-control" onClick={done}>{tr('Fermer','Close')}</DialogButton>
      </Focusable></div>
    </Focusable>
  </Root>;
}
export function openSourceDetails(source: any, onClosed?:()=>void) {
  try { showModalWithFocusReturn(<SourceDetailsDialog source={source} onClosed={onClosed} />); return true; } catch { return false; }
}
export function sourceProviderName(s: any): string { return readableProviderName(s).trim() || 'source'; }
export { sourceSupportsTransport } from './steamLikeSourceTransport';
export function triFilter(value: any, filter: string): boolean {
  if (filter === '*') return true;
  if (filter === 'yes' || filter === 'no') return value === (filter === 'yes');
  return typeof value !== 'boolean';
}
export function sizeFilter(value: any, filter: string): boolean {
  if (filter === '*') return true;
  const n = Number(value || 0);
  if (filter === 'unknown') return !(n > 0);
  if (!(n > 0)) return false;
  const gb = n / (1024 ** 3);
  if (filter === 'lt10') return gb < 10;
  if (filter === '10-50') return gb >= 10 && gb < 50;
  if (filter === '50-100') return gb >= 50 && gb < 100;
  if (filter === 'gte100') return gb >= 100;
  return true;
}
