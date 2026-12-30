import { useInstallMethodFocus } from './core/installMethodFocus';
import { linkQualityNotice } from './core/linkQualityNotice'; import { recommendedNote } from './core/recommendedMethod';
import { BusyButton } from './controllerBusyButton';
import { useRef } from 'react';
import { InstallReleaseCard } from './core/installReleaseCard';
import { linearRowButton } from './controllerLinearNav';
import { DialogButton, Dropdown, Focusable } from '@decky/ui';
import { FaDownload, FaSyncAlt, FaCheck } from 'react-icons/fa';
import { InstallMethodSummary, InstallMethodOption } from './steamLikeInstallMethodSummary';
import { sourceContentLabel, sourceTransport } from './steamLikeMetadata';
import { recommendedInstallSourceIndex } from './steamLikeInstallRecommendation';
import { sourceReadinessLabel } from './steamLikeHypervisor';
import { methodCardTitle, methodFilesLabel } from './steamLikeMethodLabels';
import { tr } from './core/i18n';
/** One word, « version », and one number — « 12 sur 46 » only while a filter hides some. */
const versionsShown=(shown:number,all:number)=>shown<all?tr(`${shown} sur ${all}`,`${shown} of ${all}`):all>1?tr(`${all} versions`,`${all} versions`):tr('1 version','1 version');
function publicMethodTitle(source: any): string {
  const transport = sourceTransport(source);
  if (transport === 'torrent') return 'Torrent';
  if (transport === 'direct') return tr('Téléchargement direct','Direct download');
  if (transport === 'local') return 'Local';
  const methods = Array.isArray(source?.download_options_summary?.methods) ? source.download_options_summary.methods.map((value: any) => String(value || '').toLowerCase()) : [];
  const known = [methods.includes('direct') ? 'Direct' : '', methods.includes('torrent') ? 'Torrent' : ''].filter(Boolean);
  return known.length ? known.join(' + ')+tr(' · vérification requise',' · check required') : tr('Mode de téléchargement à déterminer','Download mode to determine');
}

/** One A chooses the card and goes on (nothing installed before the next step); X: details. */
function ReleaseCard({s,i,selected,confirmed,onSelect,onContinue,onDetails,preferred,...rest}:any){
  return <InstallReleaseCard {...rest} s={s} i={i} selected={selected} confirmed={confirmed} preferredFocus={preferred}
    methodTitle={publicMethodTitle(s)} onDetails={onDetails?()=>onDetails(s):undefined}
    onClick={()=>{onSelect(i);onContinue();}}/>;
}

export function InstallEditionChoice({ allSources, visibleRows, idx, setIdx, installable, sourceConfirmed, setSourceConfirmed, updateMode, onContinue, onDetails, installedVersion = '', room = null }: any) {
  if (allSources.length <= 1) return null;
  // One bootstrap target per source-step mount. Filtering/sorting can rerender the list,
  // but must never nominate a new preferred focus target mid-navigation.
  const recommendedIndex=recommendedInstallSourceIndex(visibleRows.map((x:any)=>x.s),updateMode,room);
  const recommendedOriginalIndex=recommendedIndex>=0?visibleRows[recommendedIndex]?.i:-1;
  const initialFocusIndex=useRef<number>(
    // On return from confirmation, prefer the still-selected release; otherwise put
    // controller focus on the advisory best choice. The user still confirms with A.
    visibleRows.find((x:any)=>x.i===idx&&installable(x.s))?.i ?? (recommendedOriginalIndex>=0?recommendedOriginalIndex:(visibleRows.find((x:any)=>installable(x.s))?.i ?? -1))
  );
  if (visibleRows.length && !visibleRows.some((x:any)=>x.i===initialFocusIndex.current)) {
    initialFocusIndex.current = visibleRows.find((x:any)=>installable(x.s))?.i ?? visibleRows[0].i;
  }
  return <div className="gd-source-picker"><div className="gd-source-picker-title">{tr('Versions disponibles','Available versions')} <span>· {versionsShown(visibleRows.length,allSources.length)}</span></div>
    {installedVersion&&<div className="gd-edition-current-line">{tr('Version installée · ','Installed version · ')}<strong>{installedVersion}</strong></div>}
    {visibleRows.length?<div className="gd-release-list">{visibleRows.map(({s,i}:any)=><ReleaseCard installedVersion={installedVersion} key={`${s?.provider||''}:${s?.id||i}`} s={s} i={i} selected={i===idx} confirmed={sourceConfirmed} installable={installable} recommended={i===recommendedOriginalIndex} preferred={!sourceConfirmed&&i===initialFocusIndex.current} onSelect={(n:number)=>{setIdx(n);setSourceConfirmed(true)}} onContinue={onContinue} onDetails={onDetails}/>)}</div>:<div className="gd-install-warning">{tr('Aucune édition ne correspond aux filtres.','No edition matches the filters.')}</div>}
  </div>;
}

export function InstallMethodChoice({ effectiveSrc, needsMethodLookup, variantBusy, variantWarming, variantRows, allVariantRows, variantId, setVariantId, setMethodConfirmed, variantError, setVariantAttempt, methodConfirmed, advertisedTransports, transportChoice, setTransportChoice, headerExtra }: any) {
  // Keep every resolved transport reachable after the selected one filters to a single row.
  const advertised=[...new Set<string>([...(Array.isArray(advertisedTransports)?advertisedTransports:[]),...(allVariantRows||[]).map(sourceTransport)].filter((x:string)=>x&&x!=='unknown'))];
  const transportName=(x:string)=>x==='torrent'?'Torrent':x==='direct'?tr('Téléchargement direct','Direct download'):x==='local'?'Local':!x||x==='unknown'?tr('À déterminer','To determine'):x;
  const focusRoot=useRef<HTMLDivElement>(null),requestFocus=useInstallMethodFocus(focusRoot);
  const chooseVariant=(v:any)=>{const transport=sourceTransport(v);requestFocus(advertised.length>1&&(allVariantRows||variantRows).filter((row:any)=>sourceTransport(row)===transport).length===1);setTransportChoice?.(transport);setVariantId(String(v?.id||''));setMethodConfirmed(true);};
  const selected=variantRows.find((v:any)=>String(v.id||'')===variantId);
  const advised=recommendedNote(selected,variantRows),methods=[...variantRows.map((v:any,index:number)=>({data:String(v.id||''),label:<InstallMethodOption source={v} index={index} title={methodCardTitle(v,publicMethodTitle(v))} advised={advised&&String(v.id||'')===variantId?advised:''}/>}))];   // Said on the chosen method itself
  const retryLabel=variantBusy?tr('Chargement des méthodes…','Loading the methods…'):variantRows.length?tr('Actualiser les méthodes','Refresh the methods'):tr('Réessayer le chargement des méthodes','Retry loading the methods');
  const heading=<div className="gd-section-label gd-method-header"><FaDownload aria-hidden="true"/><span>{tr('Méthode de téléchargement','Download method')}</span>{headerExtra}
    {needsMethodLookup&&<div className="gd-install-retry gd-method-refresh"><BusyButton busy={variantBusy} className="gd-dialog-control" aria-label={retryLabel} title={retryLabel} onClick={()=>setVariantAttempt((v:number)=>v+1)}><FaSyncAlt aria-hidden="true"/></BusyButton></div>}
  </div>;
  if(!needsMethodLookup && variantRows.length<=1 && advertised.length<=1)return <div ref={focusRoot} className="gd-install-choice-block">{heading}<InstallMethodSummary method={effectiveSrc||{}} base={transportName(sourceTransport(effectiveSrc))}/></div>;
  return <div ref={focusRoot} className="gd-install-choice-block">{heading}
    {advertised.length>1&&<><Focusable flow-children="row" onButtonDown={linearRowButton} className="gd-method-transport-row" data-gamedeck-linear-actions="1">
      {advertised.map((m:string)=><DialogButton key={m} className={`gd-dialog-control gd-method-transport${transportChoice===m?' gd-method-selected':''}`} aria-pressed={transportChoice===m} onClick={()=>{setTransportChoice?.(m);setVariantId('');setMethodConfirmed(false)}}>{transportChoice===m?<FaCheck aria-hidden="true" style={{marginRight:6}}/>:null}{m==='direct'?'Direct':transportName(m)}</DialogButton>)}
    </Focusable><div className="gd-install-muted">{tr('Choisir le mode de téléchargement, puis sa méthode.','Choose the download mode, then its method.')}</div></>}
    {variantBusy&&<div className="gd-install-muted">{advertised.length?tr('Modes proposés : ','Modes offered: ')+advertised.map(transportName).join(' + ')+'. ':''}{variantWarming?tr('Le catalogue en ligne prépare la liste des téléchargements (jusqu’à quelques minutes la première fois)… ','The online catalog is preparing the download list (up to a few minutes the first time)… '):tr('Recherche des liens en arrière-plan… ','Looking for the links in the background… ')}{tr('La navigation reste possible dans cette fenêtre.','You can keep moving around this window.')}</div>}
    {!variantBusy&&variantRows.length===1&&<InstallMethodSummary method={variantRows[0]} base={publicMethodTitle(variantRows[0])}/>}
    {!variantBusy&&variantRows.length>1&&<div className="gd-method-list" data-gd-method-selector role="group" aria-label={tr('Méthode de téléchargement','Download method')}><Dropdown menuLabel={tr('Choisir une méthode','Choose a method')} renderButtonValue={(value)=><span className="gd-method-trigger-value">{value}</span>} rgOptions={methods} selectedOption={selected?variantId:undefined} strDefaultLabel={tr('Choisir une méthode…','Choose a method…')} onChange={(option:any)=>{const row=variantRows.find((v:any)=>String(v.id||'')===String(option?.data||''));if(row)chooseVariant(row);else{setVariantId('');setMethodConfirmed(false);}}}/>
      {selected&&<div className="gd-method-description">{sourceContentLabel(selected)} · {sourceReadinessLabel(selected)||tr('Automatique','Automatic')}{selected.requires_resolved_file_listing===true?'':` · ${methodFilesLabel(selected)}`}{Number(selected.method_uri_count||0)>Number(selected.method_file_count||1)?` · ${Number(selected.method_uri_count)-Number(selected.method_file_count||1)} ${(Number(selected.method_uri_count)-Number(selected.method_file_count||1))>1?tr('miroirs','mirrors'):tr('miroir','mirror')}`:''}{advised&&<span data-gd-method-advised>{' · '+advised}</span>}</div>}
      {selected&&linkQualityNotice(selected)&&<div className="gd-method-description" data-gd-link-quality>{linkQualityNotice(selected)}</div>}
    </div>}
    {needsMethodLookup&&!variantBusy&&!variantRows.length&&<div className="gd-install-warning">{variantError||((allVariantRows||[]).length&&transportChoice?tr('Aucune méthode de ce mode n’est installable.','No method of this mode can be installed.'):tr('Aucune méthode installable détectée.','No installable method found.'))}</div>}
    {!methodConfirmed&&!variantBusy&&variantRows.length>1&&<div className="gd-install-warning gd-install-warning-soft">{tr('Choisir la méthode à utiliser pour continuer.','Choose the method to use to go on.')}</div>}
  </div>;
}
