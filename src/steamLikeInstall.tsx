import {declaredMethodSize} from './core/releasePresentationEvidence';
import { tr } from './core/i18n';
import {releaseEditionTitle} from './core/releaseEditionTitle';
import { installSourcePlatformError } from './core/payloadPlatform';
import { useInstallSourceFocus } from './core/installSourceFocus';
import { installArtworkCandidates, installArtworkLoaded } from './core/installArtwork';
import { useInstallPreparationFocus } from './core/installPreparationFocus';
import { InstallDialogTheme } from './steamLikeInstallTheme';
import { useInstallBackgroundShield } from './core/installBackgroundShield';
import { useEffect, useRef, useState } from 'react';
import { Focusable, ModalRoot } from '@decky/ui';
import { showModalWithFocusReturn } from './core/focusReturn';
import { FaImage } from 'react-icons/fa';
import { call, clearDialogError, setDialogError, takeDialogError } from './steamLikeShared';
import { useDrives } from './steamLikeDrives';
import { CONTENT_UPDATE_ONLY, archiveLike, sourceContentLabel, steamReferenceVersion } from './steamLikeMetadata';
import { openSourceDetails, sourceUsesLibraryRoot } from './steamLikeInstallSource';
import { InstallEditionChoice, InstallMethodChoice } from './steamLikeInstallChoices';
import { PhoneDownloadStep, phoneStep, usePhoneLinks } from './core/phoneDownload';
import { InstallLocation } from './steamLikeInstallLocation';
import { InstallReady } from './steamLikeInstallReady';
import { InstallProtonFacts, useGameSoldForLinux } from './steamLikeInstallProton';
import { plainOrEmpty } from './core/plainWords';
import { installableSource, installFilterOptions, visibleInstallSources } from './steamLikeInstallSelection'; import { installStart, mostRoom, useAdviceWithRoom, useRoomyDrive } from './steamLikeInstallStart';
import { useInstallVariants } from './steamLikeInstallVariants';
import { INSTALL_DIALOG_CSS } from './steamLikeInstallStyles';
import { sanitizeFrontendError } from './core/frontendError';
import { scheduleInstallLayoutLog } from './steamLikeInstallDiag';
import { useModalSettlement } from './modalSettlement';
import { InstallConfirmFooter, InstallSourceFooter } from './steamLikeInstallFooter';
import { useLiveInstallSources } from './steamLikeLiveSources';
import { isHypervisorRelease, sourceReadinessState } from './steamLikeHypervisor';
import { focusFirstIn, useModalControllerNavigation } from './controllerModalNav';
import { installBack } from './steamLikeInstallBack';
export { sourceUsesLibraryRoot } from './steamLikeInstallSource';
type InstallStep='source'|'confirm';
import { INSTALL_TEXT as T, installHeading, installSubtitle, versionCount } from './steamLikeInstallText';
function InstallDialog({ closeModal, title, sources, initialIndex, steamAppId, installedVersion, presentationGame, updateMode = false, refreshSources, onDone, chooseVersion = false }: any) {
  const [autoInstall,setAutoInstall]=useState(true);
  useEffect(()=>{let alive=true;
    void Promise.resolve().then(()=>call('get_settings')).then(p=>{if(alive&&typeof p?.games_auto_install==='boolean')setAutoInstall(p.games_auto_install);}).catch(()=>{});
    return()=>{alive=false;};
  },[]);
  useGameSoldForLinux?.(steamAppId);   // « Windows · Wine fourni » for a Linux release of a game Steam sells for Windows only
  const initialSources = Array.isArray(sources) ? sources : [];
  const installable = (s:any) => installableSource(s) && (updateMode || sourceContentLabel(s)!==CONTENT_UPDATE_ONLY);
  const start=installStart(initialSources,initialIndex,!!chooseVersion,updateMode,refreshSources,installable);const [idx, setIdx] = useState<number>(start.idx);
  // Installed from the Launchers page, the version step is always shown — with a
  // single release too, said as such — instead of the dialog choosing it silently.
  const [step,setStep]=useState<InstallStep>(start.step);   // The recommended release first, see steamLikeInstallStart
  const [sourceConfirmed, setSourceConfirmed] = useState(start.confirmed);
  const {allSources,sourcesRefreshing,sourcesRefreshNote}=useLiveInstallSources(initialSources,refreshSources,updateMode,idx,setIdx,setStep,setSourceConfirmed,installable);
  const multiSource=allSources.length>1||!!chooseVersion;
  const [drive, setDrive] = useState('');
  const [showFilters, setShowFilters] = useState(false);
  const [filterProvider, setFilterProvider] = useState('*');
  const [filterVersion, setFilterVersion] = useState('*');
  const [filterTransport, setFilterTransport] = useState('*');
  const [filterVariant, setFilterVariant] = useState('*');
  const [filterSize, setFilterSize] = useState('*');
  const [filterCoop, setFilterCoop] = useState('*');
  const [filterMulti, setFilterMulti] = useState('*');const [filterOnline, setFilterOnline] = useState('*');   // Declared by the release
  const [sortBy, setSortBy] = useState('recent');
  const [artIndex,setArtIndex]=useState(0);
  const [storageRequested,setStorageRequested]=useState(false);
  const [storageAttempt,setStorageAttempt]=useState(0),[storageError,setStorageError]=useState('');
  const sourceStep=multiSource&&step==='source'; const driveRows=useDrives(storageRequested,storageAttempt,setStorageError);
  useAdviceWithRoom(start,allSources,updateMode,driveRows,idx,setIdx);   // A release that cannot fit comes after
  // No runtime geometry mutation — the sized .gd-install-modal panel is centred by
  // Decky's overlay, like every other GameDeck modal. We only record geometry for diagnostics.
  useEffect(()=>scheduleInstallLayoutLog(step),[step]);
  const {providers, versions} = installFilterOptions(allSources);
  const visibleRows = visibleInstallSources(allSources, {provider:filterProvider,version:filterVersion,transport:filterTransport,variant:filterVariant,size:filterSize,coop:filterCoop,multi:filterMulti,online:filterOnline,sortBy});
  const visibleKey = visibleRows.map((x) => x.i).join(',');
  useEffect(() => {
    if (visibleRows.length && !visibleRows.some((x) => x.i === idx)) {
      setIdx(visibleRows.find((x:any)=>installable(x.s))?.i ?? visibleRows[0].i);
      setSourceConfirmed(allSources.length <= 1 && !chooseVersion);
      setStorageRequested(false);
      setDrive('');
      if(multiSource)setStep('source');
    }
  }, [visibleKey]);
  const src = allSources[idx] || {};
  const {needsMethodLookup,variantWarming,variantRows,allVariantRows,variantId,setVariantId,variantBusy,variantError,setVariantAttempt,methodConfirmed,setMethodConfirmed,selectedVariant,advertisedTransports,transportChoice,setTransportChoice} = useInstallVariants(src, idx, filterTransport, !sourceStep);
  const downloadOnly=!autoInstall&&!['local','generated-demo'].includes(String((selectedVariant||src)?.kind||''));
  const effectiveSrc = selectedVariant || src;const [phoneLinks,setPhoneLinks]=usePhoneLinks(String(variantId||'')),phone=phoneStep(sourceReadinessState(effectiveSrc),effectiveSrc?.kind,!!selectedVariant,phoneLinks),humanStep=phone.offered;const hypervisor=isHypervisorRelease(effectiveSrc),nonAutomatable=phone.blocked;
  const steamVersion = steamReferenceVersion(steamAppId);
  const baseBlocked = sourcesRefreshing || !installable(effectiveSrc) || nonAutomatable || variantBusy || !visibleRows.length
    || (allSources.length > 1 && !sourceConfirmed) || (chooseVersion && !sourceConfirmed)
    || (needsMethodLookup && !selectedVariant)
    || (variantRows.length > 1 && !methodConfirmed);
  const usesLibraryRoot = sourceUsesLibraryRoot(effectiveSrc);
  useEffect(()=>{if(!sourceStep&&usesLibraryRoot)setStorageRequested(true);},[sourceStep,usesLibraryRoot]);
  const need = declaredMethodSize(effectiveSrc)?.approximate?0:Number(effectiveSrc?.size_bytes || 0);
  const recommendedNeed = need > 0 && archiveLike(effectiveSrc) ? need * 2 : need;useRoomyDrive(driveRows,drive,setDrive,need,usesLibraryRoot&&!updateMode&&!sourceStep);
  const row = drive?(driveRows || []).find((r:any)=>r.path===drive):(driveRows || []).find((r:any)=>r.selected);
  const blocked = baseBlocked||!!(usesLibraryRoot&&drive&&storageRequested&&!row);
  const short = usesLibraryRoot && !!row && need > 0 && Number(row.free || 0) < need;
  const finish = useModalSettlement(onDone, closeModal);
  const Root: any = ModalRoot;
  const heading=installHeading(sourceStep,updateMode);
  const subtitle=installSubtitle(sourceStep,downloadOnly,updateMode);
  const artCandidates=installArtworkCandidates(src,steamAppId,presentationGame);const cover=artCandidates[artIndex]||'';
  useEffect(()=>setArtIndex(0),[idx,steamAppId]);
  const enterConfirm=()=>{setShowFilters(false);setStep('confirm');};
  const backToSources=()=>{setShowFilters(false);sourceReturn.current=true;setSourceConfirmed(false);setStep('source');};
  const sourceReturn=useRef(false),modalNavRef=useRef<HTMLDivElement|null>(null),listSeen=useRef(false);if(sourceStep)listSeen.current=true;
  const folds=useState<Record<string,boolean>>({}),[openFolds,setOpenFolds]=folds;
  useEffect(()=>setOpenFolds({}),[idx,step]);
  useInstallSourceFocus(modalNavRef,sourceStep,idx,sourceReturn);
  const preparationFlow=useInstallPreparationFocus(modalNavRef,sourceStep,variantBusy||variantWarming);
  useInstallBackgroundShield(modalNavRef);
  useModalControllerNavigation(modalNavRef);
  // GameDeck picks the most reliable method; only when none can finish alone does Install ask.
  const chooseMethodFirst=!sourceStep&&!variantBusy&&variantRows.length>1&&!methodConfirmed;
  const focusFirstMethod=()=>{focusFirstIn(modalNavRef.current,'[data-gd-method-selector] button');};
  // B steps back one notch (installBack): an open fold folds, with the focus on its title; open filters close; the
  // method and drive step goes back to the list of versions; only the first step closes the window.
  const back=()=>{const notch=installBack({sourceStep,multiSource,showFilters,openFolds,forcedFold:chooseMethodFirst||nonAutomatable,listSeen:listSeen.current});
    if(notch.kind==='fold'){setOpenFolds({});setTimeout(()=>focusFirstIn(modalNavRef.current,`[data-gd-install-fold="${notch.fold}"]`),0);return;}
    if(notch.kind==='filters'){setShowFilters(false);return;}
    if(notch.kind==='versions'){backToSources();return;}
    finish(null);};
  return (
    <Root modalClassName="gd-install-modal" bHideCloseIcon closeModal={back} onCancel={back}>
      <style>{INSTALL_DIALOG_CSS}</style>
      <div ref={modalNavRef} data-gd-install-step={sourceStep?'source':'confirm'} className={`gd-install-layout${sourceStep?' gd-install-layout-source':''}`}>
        <InstallDialogTheme />
        <div className="gd-install-shell">
          <div className="gd-install-art">
            <div className="gd-install-identity">
            <div className="gd-install-cover-frame"><div className="gd-install-cover-placeholder"><FaImage/><span>{title}</span></div>{cover&&<img src={cover} alt="" onLoad={(e)=>installArtworkLoaded(e.currentTarget)} onError={()=>setArtIndex((n)=>n+1)}/>}</div>
            <div className="gd-install-art-meta"><span>{tr('Catalogue','Catalog')}</span>{/* The one title of the window: the heading of the second step is not shown (preparation styles) */}<strong>{title}</strong>{!sourceStep&&plainOrEmpty(releaseEditionTitle(src,title))&&<small data-gd-selected-edition>{plainOrEmpty(releaseEditionTitle(src,title))}</small>}{multiSource&&sourceStep&&<small data-gd-version-count>{versionCount(allSources.length)}</small>}</div>
            </div>
          </div>
          <Focusable flow-children="column" className="gd-install-main">
            <div className="gd-install-header"><div className="gd-install-title-wrap"><span className="gd-install-step">{sourceStep?T.firstStep:heading}</span><h2>{sourceStep?heading:title}</h2>{subtitle&&<p>{subtitle}</p>}{updateMode&&(sourcesRefreshing||sourcesRefreshNote)&&<div className="gd-live-release-status">{sourcesRefreshing?T.refreshing:sourcesRefreshNote}</div>}</div></div>
            <div className="gd-install-body">
              {sourceStep?<>
                <InstallEditionChoice room={mostRoom(driveRows)} installedVersion={installedVersion} allSources={allSources} visibleRows={visibleRows} idx={idx} setIdx={setIdx} installable={installable} sourceConfirmed={sourceConfirmed} setSourceConfirmed={setSourceConfirmed} updateMode={updateMode} onContinue={enterConfirm} onDetails={(row:any)=>openSourceDetails(row)} />
              </>:<InstallReady updateMode={updateMode} multiSource={multiSource} backToSources={backToSources} effectiveSrc={effectiveSrc} need={need} recommendedNeed={recommendedNeed} steamVersion={steamVersion} installedVersion={installedVersion} drive={usesLibraryRoot&&!updateMode?row:null} short={short} forceChoices={chooseMethodFirst||nonAutomatable} openDetails={()=>openSourceDetails(effectiveSrc)} folds={folds}
                notices={<><InstallProtonFacts source={effectiveSrc} steamAppId={steamAppId} title={title} game={presentationGame}/>{!variantBusy && (!visibleRows.length || !installable(effectiveSrc)) && <div className="gd-install-warning">{installSourcePlatformError(effectiveSrc)||T.noMethod}</div>}</>}
                choices={<Focusable flow-children={preparationFlow} className={`gd-install-prepare-grid${updateMode?' gd-install-prepare-update':''}`}><Focusable flow-children="column" data-gd-preparation-column className="gd-install-prepare-methods"><InstallMethodChoice effectiveSrc={effectiveSrc} needsMethodLookup={needsMethodLookup} variantBusy={variantBusy} variantWarming={variantWarming} variantRows={variantRows} allVariantRows={allVariantRows} variantId={variantId} setVariantId={setVariantId} setMethodConfirmed={setMethodConfirmed} variantError={variantError} setVariantAttempt={setVariantAttempt} methodConfirmed={methodConfirmed} advertisedTransports={advertisedTransports} transportChoice={transportChoice} setTransportChoice={setTransportChoice} headerExtra={humanStep&&!variantBusy&&<PhoneDownloadStep provider={String(src.provider||'')} release={String(src.id||'')} variant={String(variantId||'')} source={src} count={phoneLinks} onReceived={setPhoneLinks}/>} />
                </Focusable>{!updateMode&&<Focusable flow-children="column" data-gd-preparation-column className="gd-install-prepare-location"><InstallLocation title={title} updateMode={updateMode} usesLibraryRoot={usesLibraryRoot} effectiveSrc={effectiveSrc} rows={driveRows} drive={drive} setDrive={setDrive} need={need} recommendedNeed={recommendedNeed} storageRequested={storageRequested} storageError={storageError} requestStorage={()=>{setStorageRequested(true);setStorageAttempt(n=>n+1);}} /></Focusable>}</Focusable>}/>
              }
            </div>
            {sourceStep?<InstallSourceFooter showFilters={showFilters} setShowFilters={setShowFilters} finish={finish} filterProps={{allSources,showFilters,setShowFilters,providers,versions,filterProvider,setFilterProvider,filterVersion,setFilterVersion,filterTransport,setFilterTransport,filterVariant,setFilterVariant,filterSize,setFilterSize,filterCoop,setFilterCoop,filterMulti,setFilterMulti,filterOnline,setFilterOnline,sortBy,setSortBy,variantRows,setMethodConfirmed}}/>:<InstallConfirmFooter disabled={nonAutomatable || variantBusy || (!chooseMethodFirst && blocked) || (!updateMode && short)} multiSource={multiSource} backToSources={backToSources} effectiveSrc={effectiveSrc} openSourceDetails={openSourceDetails} finish={finish} label={nonAutomatable?T.human:(!sourceStep && needsMethodLookup && !variantBusy && !variantRows.length)?T.methodUnavailable:variantBusy?T.methodsLoading:(chooseMethodFirst?T.chooseMethod:(hypervisor?T.installHypervisor:(!downloadOnly?(updateMode?T.applyVersion:T.install):(updateMode?T.downloadVersion:T.download))))} onInstall={()=>{if(chooseMethodFirst){focusFirstMethod();return;}if(blocked||(!updateMode&&short))return;finish({sourceIndex:idx,source:src,downloadOnly,sourcesSnapshot:allSources,variantId:selectedVariant?.id||'',installRoot:!updateMode&&usesLibraryRoot&&drive?drive:'',isDefault:updateMode||!usesLibraryRoot||!drive||!!row?.selected});}}/>}
          </Focusable>
        </div>
      </div>
    </Root>
  );
}

export function takeInstallDialogError(): string { return takeDialogError(); }

export function openInstallDialog(title: string, sources: any[], initialIndex = 0, steamAppId = 0, installedVersion = '', presentationGame?: any, options?: { chooseVersion?: boolean }): Promise<any> {
  clearDialogError();
  return new Promise((resolve) => {
    let settled = false;
    const done = (v: any) => { if (!settled) { settled = true; resolve(v); } };
    try { showModalWithFocusReturn(<InstallDialog title={title} sources={sources} initialIndex={initialIndex} steamAppId={steamAppId} installedVersion={installedVersion} presentationGame={presentationGame} chooseVersion={!!options?.chooseVersion} onDone={done} />); }
    catch (e) { setDialogError(e); console.error('[GameDeck] install dialog', sanitizeFrontendError(e)); done(null); }
  });
}

/** Release chooser for an in-place update. It reuses the exact source/method selector
 * but never asks for an install drive: the backend remains bound to install_dir. */
export function openUpdateReleaseDialog(title: string, sources: any[], initialIndex = 0, steamAppId = 0, installedVersion = '', refreshSources?: () => Promise<any[]>, presentationGame?: any): Promise<any> {
  clearDialogError();
  return new Promise((resolve) => {
    let settled = false;
    const done = (v: any) => { if (!settled) { settled = true; resolve(v); } };
    const sourceKey=(sources || []).map((s:any)=>`${String(s?.provider||'')}:${String(s?.id||'')}`).join('|');
    try { showModalWithFocusReturn(<InstallDialog key={`update:${title}:${sourceKey}`} updateMode={true} title={title} sources={sources} initialIndex={initialIndex} steamAppId={steamAppId} installedVersion={installedVersion} presentationGame={presentationGame} refreshSources={refreshSources} onDone={done} />); }
    catch (e) { setDialogError(e); console.error('[GameDeck] update release dialog', sanitizeFrontendError(e)); done(null); }
  });
}
