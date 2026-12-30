import { renderAppScreen } from './appScreens';
import { watchDeckyExports } from './core/deckyExports';
import {SettingsControl} from './core/settingsControl';
import { StoreFrame, StoreScreen } from './core/storeFrame';
import { publishFinishedTransfers } from './core/storeDownloads';
import { playInstalledGame } from './screens/downloads';
import { useEffect, useMemo, useRef, useState } from 'react';
import { ButtonItem, Focusable, Navigation, PanelSection, PanelSectionRow, TextField, ProgressBar } from '@decky/ui';
import {
  FaSearch,
  FaDownload,
  FaBook,
  FaPlug,
  FaCog,
  FaArrowLeft,
  FaPlay,
  FaImage,
  FaWrench,
  FaSync,
  FaSteam,
  FaDatabase,
} from 'react-icons/fa';
import {
  refreshCatalogCache,
  syncCatalogToSteam,
  syncCatalogShortcut,
  syncCollections,
  cleanupGameDeckShortcutIds,
  cleanupLegacyGameDeckShortcuts,
  removeGameDeckCollections,
  runSteamShortcut,
  type CatalogGame,
} from './steamCatalog';
import { getTileBadgeStatus } from './steamEnhancements';
import { getSteamDownloadsBridgeStatus } from './steamDownloads';
import { getSteamNativeV2BridgeStatus, nativeBridgeSnapshot, subscribeNativeBridgeSnapshot, SearchResult, StoreOffer } from './steamNativeV2';
import { ControllerScreen, bytes, confirmAction, openPairing, openDiagnosticShare, pickFile, pickFolder } from './controllerUx';
import { remoteSourceTypes, runners, shortDuration, sourceLabel, sourceTypes, st } from './core/runtime';
import { syncSteamShortcut } from './core/steamShortcut';
import { useKept } from './core/keptState';
import { useTransferViewState } from './hooks/useTransferViewState';
import { Cover, Tool } from './components/common';
import { useStoreNavigation } from './core/useStoreNavigation';
import { useSourceForm } from './hooks/useSourceForm';
import { receiveSourceFromPhone } from './core/sourceFormPhone';
import { consumeRequestedStoreEntry, exitFullscreenStore, GAMEDECK_STORE_ROUTE, screenBumper, storeTabIndex, STORE_TABS } from './core/storeNavigation';
import { returnHereAfterPlay, takePlayReturn } from './core/playReturn';
import { onAppLifetime } from './core/gameActivity';
/** « Jouer » from a game's page of the Catalogue: back on that page after « Quitter » (core/playReturn). */
const PLAY_RETURN = {
  here: (appId: number, view: string, card: any) => returnHereAfterPlay(appId, view, card, { lifetime: onAppLifetime, navigate: () => { try { Navigation.Navigate(GAMEDECK_STORE_ROUTE); } catch {} } }),
  take: (view: string) => takePlayReturn(view),
};
import { libraryShortcuts, shortcutProgram } from './core/storeSourceStart';
import { shortcutsHere } from './core/storeSource';
import type { HereReaders } from './core/catalogHere';
/** What a game's sheet reads to know whether the console has the game already by another way (core/catalogHere): Steam's
 * library shortcuts and their programs, matched as nova.stores matches them. */
const HERE_READERS: HereReaders = { shortcuts: () => libraryShortcuts(), exeOf: shortcutProgram, match: (rows, list, exeOf) => shortcutsHere(rows, list, exeOf) };
import { requestSteamMenuProbe } from './steamStoreMenuExperimental';
import { usePluginUpdateController } from './hooks/usePluginUpdateController';
import { useManagedLibraryController } from './hooks/useManagedLibraryController';
import { useHistoryController } from './hooks/useHistoryController';
import { useProviderRegistryController } from './hooks/useProviderRegistryController';
import { useCatalogJobsController } from './hooks/useCatalogJobsController';
import { useAppRpc } from './hooks/useAppRpc';
import { useAppRuntime } from './hooks/useAppRuntime';
import {consumeModalGame} from './core/settingsModalReturn';
import { tr } from './core/i18n';
import { CxField, CxMore, CxStatus, GdButton, said } from './ui/gd';
import { gx } from './core/gdLook';
/** Every text field of the screens is the charter's (stable identity: a field defined per render would lose its focus). */
function CxTextField(props: any) { return <CxField><TextField {...props} /></CxField>; }
export type AppProps = { fullscreen?: boolean; initialView?: string; storeEntryView?: string; frontendVersion?: string };
function useAppScreen({ fullscreen = false, initialView = 'home', storeEntryView, frontendVersion = '2.2.0-rc942' }: AppProps = {}) {
  const initialTab = useMemo(() => initialView === 'catalog-discovery' ? (storeEntryView ?? consumeRequestedStoreEntry(initialView)) : initialView, [initialView, storeEntryView]);
  const storeMode = fullscreen && initialView === 'catalog-discovery';
  const { view, setView, replaceView, lastBackView, viewNow, goBack: historyBack } = useStoreNavigation(initialTab, storeMode, !fullscreen);
  // the store's route and the settings' own (GAMEDECK_SETTINGS_ROUTE): B on their first page leaves the route
  const goBack = () => historyBack(storeMode || (fullscreen && initialView === 'settings') ? exitFullscreenStore : undefined);
  const storeTab = useRef(0);
  const inputSession = useRef({at:0,dir:0,kind:''});
  storeTab.current = storeTabIndex(view, storeTab.current);
  const { downloads, setDownloads, torrentJobs, setTorrentJobs, transfersReady, setTransfersReady } = useTransferViewState();
  const [status, setStatus] = useKept<any>({}),
    [backendDiag, setBackendDiag] = useKept<any>(null),
    [diag, setDiag] = useState<any>(null),
    [settings, setSettings] = useKept<any>({});
  const [providers, setProviders] = useKept<any[]>([]),
    [library, setLibrary] = useKept<any[]>([]),
    [compat, setCompat] = useKept<any[]>([]),
    [logs, setLogs] = useKept<any[]>([]),
    [catalog, setCatalog] = useKept<CatalogGame[]>([]),
    [catalogInfo, setCatalogInfo] = useKept<any>({}),
    [storage, setStorage] = useKept<any[]>([]);
  const [q, setQ] = useState(''),
    [results, setResults] = useState<any[]>([]),
    [msg, setMsgRaw] = useState(''),
    [selectedResult, setSelectedResult] = useState<any>(null),
    [selectedGame, setSelectedGame] = useState<any>(()=>fullscreen?null:consumeModalGame()),
    [variants, setVariants] = useState<any[]>([]),
    [searchBusy, setSearchBusy] = useState(false),
    [variantsBusy, setVariantsBusy] = useState(false);
  const variantsRequest = useRef(0);
  const {state:sourceState, session:sourceForm} = useSourceForm(!fullscreen);
  const {srcId,srcName,srcLocation,srcAux,srcType,sourceBusy,sourceActionResult} = sourceState;
  const setSrcId=(value:string)=>sourceForm.set('srcId',value);
  const setSrcName=(value:string)=>sourceForm.set('srcName',value);
  const setSrcLocation=(value:string)=>sourceForm.set('srcLocation',value);
  const setSrcAux=(value:string)=>sourceForm.set('srcAux',value);
  const setSrcType=(value:string)=>sourceForm.set('srcType',value);
  const setSourceBusy=(value:string)=>sourceForm.set('sourceBusy',value);
  const setSourceActionResult=(value:any)=>sourceForm.set('sourceActionResult',value);
  const sourceView=view==='source-add'||view.startsWith('source:');
  useEffect(()=>{
    if(!sourceState.nextView)return;
    const next=sourceState.nextView;sourceForm.set('nextView','');
    if(sourceView)replaceView(next);
  },[sourceState.nextView,sourceView]);
  const [qbitBusy, setQbitBusy] = useState(false);
  const [qbitActionResult, setQbitActionResult] = useState<any>(null);
  const [qmError, setQmError] = useState('');
  const [qUrl, setQUrl] = useState('http://127.0.0.1:8080'),
    [qUser, setQUser] = useState(''),
    [qPass, setQPass] = useState(''),
    [magnet, setMagnet] = useState(''),
    [itchKey, setItchKey] = useState('');
  const [syncProgress, setSyncProgress] = useState(''),
    [maintenanceJob, setMaintenanceJob] = useState<any>({phase:'idle',kind:'',current:'',progress:0,done:0,total:0,detail:'',error:''}),
    [torrentAnalysis, setTorrentAnalysis] = useState<any>(null),
    [selectedTorrentJob, setSelectedTorrentJob] = useState<any>(null);
  const [qm, setQm] = useKept<any>(null);
  const [am, setAm] = useKept<any>(null);
  const [sgdbStatus, setSgdbStatus] = useState<any>({});
  const [ariaNotice, setAriaNotice] = useState('');
  const [smoke, setSmoke] = useState<any>(null);
  const [deps, setDeps] = useState<any>({items:[],ready:0,total:0,loading:false,error:''});
  const [moveTarget, setMoveTarget] = useState('');
  const [operations, setOperations] = useKept<any>({items:[]});
  const [controllerState, setControllerState] = useKept<any>({});
  const [catalogProviders, setCatalogProviders] = useKept<string[]>([]);
  // Mirror of the Steam Search/Store injections (not reachable with the D-pad there).
  const [bridgeVersion, setBridgeVersion] = useState(nativeBridgeSnapshot.version);
  useEffect(() => subscribeNativeBridgeSnapshot(() => setBridgeVersion(nativeBridgeSnapshot.version)), []);
  const [wizardStep, setWizardStep] = useState(0);
  useEffect(watchDeckyExports, []);  // A Steam update that drops a component GameDeck uses is named in the report.
  const { settingsRef, msgAt, deliverToast, deliverEvent, setMsg, actionRpc, passiveRpc, checkGameUpdates } =
    useAppRpc({ settings, controllerState, setMsgRaw });
  const {
    pluginUpdate, setPluginUpdate, updateProgress, setUpdateProgress,
    updRepo, setUpdRepo, updBase, setUpdBase, updKey, setUpdKey,
  } = usePluginUpdateController(deliverToast);
  const {
    managedLibrary, managedLibraryTotal, managedLibraryCategories, managedLibraryBusy, managedRootRef, managedBackRef, focusManagedDetail, returnManagedFocus, pageSize: managedLibraryPageSize, libQuery, setLibQuery, libFilter, setLibFilter,
    libSort, setLibSort, libDescending, setLibDescending, libProvider, setLibProvider,
    libRunner, setLibRunner, libCategoryFilter, setLibCategoryFilter, selectedManaged, setSelectedManaged,
    libCategory, setLibCategory, libNotes, setLibNotes, libPage, setLibPage, libGrid, setLibGrid,
    loadManagedLibrary,
  } = useManagedLibraryController(view, actionRpc, fullscreen);
  const { historyRows, setHistoryRows, historyEvent, setHistoryEvent, historyStatus, setHistoryStatus, historyPage, setHistoryPage, loadHistory } =
    useHistoryController(view, passiveRpc, actionRpc, setMsg);
  const { registryStatus, setRegistryStatus, registryItems, setRegistryItems, registryUrl, setRegistryUrl, registryKeyId, setRegistryKeyId, registryPubKey, setRegistryPubKey } =
    useProviderRegistryController(view, passiveRpc);
  const { loadDependencies, refreshLive, refresh, qmPhase, installAria2, uninstallAria2, installManaged } = useAppRuntime({
    view, settings, status, backendDiag, providers, compat, catalogInfo, catalog, catalogProviders, storage, am, controllerState, operations,
    library, downloads, torrentJobs, logs, qm, qbitBusy, setBackendDiag, setStatus, setProviders, setCompat, setSettings, setCatalogInfo, setCatalog,
    setCatalogProviders, setStorage, setAm, setControllerState, setOperations, setLibrary, setTransfersReady, setDownloads, setTorrentJobs, setLogs, setDeps,
    setQUrl, setQUser, setQm, setQmError, setQbitBusy, setAriaNotice, setDiag, actionRpc, passiveRpc, deliverToast, deliverEvent, msgAt, setMsgRaw, setMsg, replaceView,
  });
  const {
    metaJob, setMetaJob, setCatalogJobs,
    runAutoMetadata, doCatalogSync,
    catalogSyncJob, catalogEnrichJob, catalogSyncActive, catalogEnrichActive,
    catalogMetadataActive, catalogMetadataVisible,
  } = useCatalogJobsController({
    view, passiveRpc, actionRpc, setMsg, setCatalog, setSyncProgress,
    settingsRef, refresh, checkGameUpdates,
  });
  // Provider list comes from the backend overview (whole catalogue, not the 20 preview rows).
  const libraryProviders=['all',...(catalogProviders.length?catalogProviders:Array.from(new Set(catalog.flatMap((g:any)=>(g.sources||[]).map((x:any)=>String(x.provider||'')).filter(Boolean)))))];
  const libraryRunners=['all','native','wine','proton','umu'];
  const header = (title: string) => (
    // In the Quick Access panel the title starts where the sections' titles start (their 16 px inset)
    <div style={{ display: 'flex', alignItems: 'center', gap: 8, margin: '2px 0 10px', paddingLeft: fullscreen ? 0 : 16 }}>
      {/* Pointer shortcut; ControllerScreen and detail actions own gamepad Back. */}
      {/* In the Quick Access panel Decky's own head (« ← GameDeck ») is the one arrow; B goes back */}
      {fullscreen && view !== 'home' && !(storeMode && STORE_TABS.some(tab => tab.view === view)) && (
        <div role="button" aria-label={tr("Retour","Back")} onClick={goBack} title={tr("Retour (B)","Back (B)")}
          style={{display:'flex',alignItems:'center',justifyContent:'center',gap:5,minWidth:34,height:34,padding:'0 8px',boxSizing:'border-box',borderRadius:4,background:gx.surface,cursor:'pointer',flex:'0 0 auto'}}>
          {/* The arrow cannot take the pad's focus. No « B » written beside it — Steam's legend names B. */}
          <FaArrowLeft />
        </div>
      )}
      {/* The title alone — the versions are in Settings › About GameDeck. */}
      <div style={{ fontSize: 18, fontWeight: 800 }}>{title}</div>
    </div>
  );
  // A sober state, shown only while the backend does not answer; its stage and error are under « Détails ».
  const backendBanner = status?.backend_ready === false ? (
    <PanelSection>
      <PanelSectionRow><CxStatus tone={status?.backend_error?'error':'busy'} label={status?.backend_error?tr('Le Catalogue ne répond pas. Réessayer dans un instant.','The Catalog is not answering. Try again in a moment.'):tr('Le Catalogue démarre…','The Catalog is starting…')}/></PanelSectionRow>
      <PanelSectionRow><ButtonItem onClick={async()=>{const st=await actionRpc('get_status',[],tr('État du Catalogue','The Catalog status'),5000);if(st?.version)setStatus(st);}}>{tr('Réessayer','Try again')}</ButtonItem></PanelSectionRow>
      <PanelSectionRow><CxMore Control={ButtonItem}>
        <CxStatus tone="info" label={<>{status?.backend_error?tr('Catalogue pas encore prêt','Catalog not ready yet'):tr('Le Catalogue démarre','The Catalog is starting')} {tr('· étape :','· step:')} {status?.backend_stage||backendDiag?.stage||tr('inconnue','unknown')}</>} detail={status?.backend_error||undefined}/>
        <ButtonItem onClick={async()=>{const d=await actionRpc('get_backend_diagnostic',[],tr('Vérification du Catalogue','Catalog check'),5000);setBackendDiag(d);const st=await actionRpc('get_status',[],tr('État du Catalogue','The Catalog status'),5000);if(st?.version)setStatus(st);setMsg(d?.error?said.error(tr(`Le service du Catalogue ne répond pas (étape : ${d.stage}) : ${d.error}`,`The Catalog’s service does not answer (step: ${d.stage}): ${d.error}`)):said.ok(tr(`Le service du Catalogue répond · ${d?.backend_version||st?.version||''}`,`The Catalog’s service answers · ${d?.backend_version||st?.version||''}`)));}}>{tr('Vérifier à nouveau le service du Catalogue','Check the Catalog’s service again')}</ButtonItem>
      </CxMore></PanelSectionRow>
    </PanelSection>
  ) : null;
  // (a folder path shown as "URL HTTPS", a URL saved as a Flatpak remote name...).
  const cycleSource = () => {
    setSrcType(sourceTypes[(sourceTypes.indexOf(srcType) + 1) % sourceTypes.length]);
    setSrcLocation(''); setSrcAux('');
  };
  const openSource = (p: any) => {
    sourceForm.reset();
    setSrcId(p?.id || ''); setSrcName(p?.name || ''); setSrcType(p?.type || 'auto'); setSrcAux('');
    if (p?.type === 'localfolder') setSrcLocation(p?.path || '');
    else if (p?.type === 'itch') setSrcLocation(p?.butler_path || '');
    else if (p?.type === 'gog') { setSrcLocation(p?.auth_path || ''); setSrcAux(p?.gogdl_path || ''); }
    else if (p?.type === 'manifest') { setSrcLocation(p?.url || ''); setSrcAux(p?.resolver_url || ''); }
    else if (p?.type === 'flathub') setSrcLocation(p?.remote || 'flathub');
    else setSrcLocation(p?.url || '');
    setView('source:' + p.id);
  };
  const openSourceAdd = () => {
    sourceForm.reset();
    setSrcId('');
    setSrcName('');
    setSrcLocation('');
    setSrcAux('');
    setSrcType('auto');
    setSourceBusy('');
    setSourceActionResult(null);
    setMsgRaw('');
    setView('source-add');
  };
  const setSetting = async (patch: any) => {
    const r = await actionRpc('update_settings', [patch], tr('Enregistrement des paramètres','Saving the settings'));
    if (r && !r?.rpc_error) {
      setSettings(r || {});
      // Steam integrations (fiches, Téléchargements, badges, Native V2, onglets) apply live.
      if (!r?.error) { try { window.dispatchEvent(new CustomEvent('gamedeck-settings-changed', { detail: r })); } catch {} }
    }
    if (r?.error && !r?.rpc_error) setMsg(said.error(r.error));
    return r;
  };
  const fillSourceFromPhone = (saveNow=false) => receiveSourceFromPhone(sourceForm,saveNow,{actionRpc,refresh,setMsg});
  const persistSetting = async (patch:any, success='') => {
    const r=await setSetting(patch);
    if (!r || r?.rpc_error || r?.error) return false;
    // Some settings persist successfully but their live side-effect can fail (for
    // example qBittorrent queue policy while the WebUI is offline). Never hide it
    // behind a green success message.
    if (r?.warning) { setMsg(said.warn(String(r.warning))); return true; }
    if (success) setMsg(success);
    return true;
  };
  const saveInstallRoot = async (path: string, success = tr('Stockage enregistré','Storage saved')) => {
    const r = await setSetting({ install_root: path });
    if (!r || r?.rpc_error || r?.error) return false;
    await refresh();
    setMsg(said.ok(success));
    return true;
  };
  // Outside the Catalogue, ControllerScreen is intentionally remounted only when the logical view changes.
  // This gives Focusable.autoFocus a single deterministic bootstrap per screen while
  // preserving the same navigation tree across polling/state rerenders inside a screen.
  // In the full-screen Catalogue the frame around the page stays (core/storeFrame) and only the page is remounted.
  // The back of a rubric's own page: every one this app made, for a page may be drawn again with the one of an earlier drawing
  const ownBacks = useRef(new WeakSet<() => void>()).current; ownBacks.add(goBack);
  const RoutedControllerScreen = useMemo(() => storeMode ? StoreScreen
    : (props: any) => <ControllerScreen {...props} inputSession={inputSession} onBumper={screenBumper(!!props.sheet, false, undefined, props.onBumper)} />, [storeMode ? '' : view, storeMode]);
  const frame = storeMode ? { view, setView: replaceView, selectedTab: storeTab.current, inputSession, ownBacks } : null;
  const steamGridDbPluginPresent = () => {
    try {
      const ps=(window as any).DeckyPluginLoader?.plugins || (window as any).decky?.plugins || [];
      return Array.isArray(ps) && ps.some((p:any)=>String(p?.name||'').toLowerCase().replace(/\s/g,'')==='steamgriddb');
    } catch { return false; }
  };
  const refreshSgdb = async () => { const r=await passiveRpc('steamgriddb_status',[],10000).catch(()=>null); if(r)setSgdbStatus(r); };
  const testSgdb = async () => {
    setMsg('Test SteamGridDB…'); const r=await actionRpc('steamgriddb_test', [], tr('Essai de SteamGridDB','Trying SteamGridDB'));
    setMsg(r?.ok ? said.ok(tr(`Clé SteamGridDB valide · ${r.results || 0} ${(r.results || 0)>1?'résultats':'résultat'}`,`SteamGridDB key works · ${r.results || 0} ${(r.results || 0)>1?'results':'result'}`)) : said.error(r?.error||tr('Échec','Failed')));
    await refreshSgdb();
  };
  // The moment that ends a transfer is shown on every page of the Catalogue, not only on Downloads.
  const screenCtxRef = useRef<any>(null);
  useEffect(() => { publishFinishedTransfers(torrentJobs || [], row => playInstalledGame(screenCtxRef.current, row)); }, [torrentJobs]);
  const screenCtx = { hereReaders: HERE_READERS, transfersReady, lastBackView, playReturn: PLAY_RETURN, ButtonItem: (sourceView||['sources','storage','catalog','qbit','plugin-update','provider-registry','dependencies'].includes(view)?SettingsControl:ButtonItem) as React.ComponentType<any>, ControllerScreen: RoutedControllerScreen, Cover, DialogButton: GdButton, FaBook, FaCog, FaDatabase, FaDownload, FaImage, FaPlay, FaPlug, FaSearch, FaSteam, FaSync, FaWrench, Focusable, Navigation, PanelSection, PanelSectionRow, ProgressBar, SearchResult, StoreOffer, TextField: CxTextField, Tool, actionRpc, am, ariaNotice, backendBanner, bridgeVersion, bytes, catalog, catalogEnrichActive, catalogEnrichJob, catalogInfo, catalogMetadataActive, catalogMetadataVisible, catalogSyncActive, catalogSyncJob, cleanupGameDeckShortcutIds, cleanupLegacyGameDeckShortcuts, compat, confirmAction, controllerState, cycleSource, deliverToast, deps, diag, doCatalogSync, downloads, fillSourceFromPhone, fullscreen, frontendVersion, storeMode, getSteamDownloadsBridgeStatus, getSteamNativeV2BridgeStatus, getTileBadgeStatus, goBack, header, historyEvent, historyPage, historyRows, historyStatus, installAria2, installManaged, itchKey, libCategory, libCategoryFilter, libDescending, libFilter, libGrid, libNotes, libPage, libProvider, libQuery, libRunner, libSort, library, libraryProviders, libraryRunners, loadDependencies, loadHistory, loadManagedLibrary, logs, magnet, managedLibrary, managedLibraryTotal, managedLibraryCategories, managedLibraryBusy, managedRootRef, managedBackRef, focusManagedDetail, returnManagedFocus, managedLibraryPageSize, maintenanceJob, metaJob, moveTarget, msg, nativeBridgeSnapshot, openDiagnosticShare, openPairing, openSource, openSourceAdd, operations, passiveRpc, persistSetting, pickFile, pickFolder, pluginUpdate, providers, q, qPass, qUrl, qUser, qbitActionResult, qbitBusy, qm, qmError, qmPhase, refresh, refreshCatalogCache, refreshLive, refreshSgdb, requestSteamMenuProbe, registryItems, registryKeyId, registryPubKey, registryStatus, registryUrl, remoteSourceTypes, removeGameDeckCollections, replaceView, results, runAutoMetadata, runSteamShortcut, runners, saveInstallRoot, searchBusy, selectedGame, selectedManaged, selectedResult, selectedTorrentJob, setCatalogJobs, setDeps, setDiag, setHistoryEvent, setHistoryPage, setHistoryRows, setHistoryStatus, setItchKey, setLibCategory, setLibCategoryFilter, setLibDescending, setLibFilter, setLibGrid, setLibNotes, setLibPage, setLibProvider, setLibQuery, setLibRunner, setLibSort, setMagnet, setMaintenanceJob, setMetaJob, setMoveTarget, setMsg, setMsgRaw, setOperations, setPluginUpdate, setQ, setQPass, setQUrl, setQUser, setQbitActionResult, setQbitBusy, setQm, setRegistryItems, setRegistryKeyId, setRegistryPubKey, setRegistryStatus, setRegistryUrl, setResults, setSearchBusy, setSelectedGame, setSelectedManaged, setSelectedResult, setSelectedTorrentJob, setSettings, setSmoke, setSourceActionResult, setSourceBusy, setSrcAux, setSrcId, setSrcLocation, setSrcName, setSyncProgress, setTorrentAnalysis, setUpdBase, setUpdKey, setUpdRepo, setUpdateProgress, setVariants, setVariantsBusy, setView, setWizardStep, settings, settingsRef, sgdbStatus, shortDuration, smoke, sourceActionResult, sourceBusy, sourceLabel, srcAux, srcId, srcLocation, srcName, srcType, st, status, steamGridDbPluginPresent, storage, syncCatalogShortcut, syncCatalogToSteam, syncCollections, syncProgress, syncSteamShortcut, testSgdb, torrentAnalysis, torrentJobs, uninstallAria2, updBase, updKey, updRepo, updateProgress, variants, variantsBusy, variantsRequest, view, viewNow, wizardStep };
  screenCtxRef.current = screenCtx;
  return { frame, screenCtx, selectedResult, sourceView, sourceState, sourceForm, msg, setMsg, setMsgRaw };
}
/** Everything a screen is given. Inferred from what the app builds: a name a screen reads that the app does not give is a compile error. */
export type ScreenCtx = ReturnType<typeof useAppScreen>['screenCtx'];
export type ScreenRoute = Omit<ReturnType<typeof useAppScreen>, 'frame'>;
export function App(props: AppProps = {}) {
  const { frame, ...route } = useAppScreen(props), screen = renderAppScreen(route);
  return frame ? <StoreFrame {...frame}>{screen}</StoreFrame> : screen;
}
