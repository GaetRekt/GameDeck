import { cancelPendingWebFocusRemount } from './core/focusReturn';
import { stopTargetSmokePolling } from './core/targetSmokeClient';
import { definePlugin, routerHook } from '@decky/api';
import { FaShoppingBag } from 'react-icons/fa';
import { rpcWithTimeout, beginRpcLifetime } from './core/rpc';
import { sanitizeFrontendError } from './core/frontendError';
import { installFrontendTelemetry, registerTelemetrySource, discoveryDiagnosticStatus } from './core/frontendTelemetry';
import { steamRuntimeIndexRows } from './core/runtime';
import { UiTraceRealm } from './core/uiTrace';
import { startTransferPush } from './core/transferPush';
import { startLaunchModeListener, startCommunityOrphanSweep, startPresenceEvents } from './core/launchModeListener';
import { startPresenceJoin } from './core/presenceJoin'; import { startPrerequisiteNotice } from './core/prerequisiteNotice'; import { startPlayerName } from './core/playerName';
import { startBorrowedIdentity } from './core/borrowedIdentity';
import { applyCatalogAppDetailsPatch, registerPlaytimeListener,
  startCatalogCacheWarmup, kickDeferredSteamArtwork, kickSteamPresentationAutoRepair, startDeferredSteamArtwork, startSteamPresentationAutoRepair, stopDeferredSteamArtwork, stopSteamPresentationAutoRepair, stopSteamArtworkSignaturePersistence,
} from './steamCatalog'; import { cancelSteamCatalogBulkOperation } from './steamCatalogUpkeepOpen';
import { applyTileBadges, applyNativeCatalogTabs, applySteamLibraryReturnKeeper } from './steamEnhancements';
import { applySteamDownloadsPatch } from './steamDownloads';
import { applySteamNativeV2Bridges } from './steamNativeV2';
import { App } from './lazyApp';   // The screens load at their first opening
import { fullscreenRoutes } from './core/fullscreenRoutes';
import { GAMEDECK_SETTINGS_ROUTE, GAMEDECK_STORE_ROUTE } from './core/storeNavigation';
import { applyExperimentalSteamStoreMenu, steamStoreMenuStatus } from './steamStoreMenuExperimental';
import { registerQuickAccessGameDeck, quickAccessGameDeckStatus } from './core/quickAccessGameDeck';
import { guarded } from './components/errorBoundary';
import { startBackgroundNotifier } from './core/backgroundNotifier';
import { startBackgroundResume } from './core/backgroundResume';
import { startGameActivity } from './core/gameActivity';
import { stopUiActivityTracking } from './core/uiActivity';
import { inputBusStatus, releaseAllCapture } from './core/inputBus';
import { startProgressiveMediaPrefetch, stopProgressiveMediaPrefetch } from './core/progressiveMedia';
import { startSteamCatalogPopulationAgent } from './steamCatalogPopulationAgent';
import { integrationSync, type SteamIntegration } from './core/steamIntegrations';
import { settingsWhenReady } from './core/readySettings';
import { startSteamGameCovers, stopSteamGameCovers } from './core/steamGameCovers'; import { startArtworkFitPass, stopArtworkFitPass } from './core/artworkFitPass';
import { startDirectResumeAfterReload, stopDirectResumeAfterReload } from './core/directResumeAfterReload';
import { AccountSignInCard, startAccountSignInWatch } from './core/accountSignIn'; import { startGameDeckAchievements } from './core/gameDeckAchievements'; import { startGameDeckStore } from './core/storeSourceStart';
import { tr, lang } from './core/i18n'; import { QamTitle } from './core/qamTitle'; import { CxQamPanel, cxLookJoin } from './ui/console'; import { GD_LOOK_PLUGIN } from './core/gdLook'; import { resetModuleState } from './core/moduleReset'; import { applyCollectionsKeeper } from './steamCollectionsKeeper'; import { applyPlaceholderHider } from './steamPlaceholderHide'; import { applyNameRestore } from './steamNameRestore';
const FRONTEND_VERSION = '2.2.0-rc943';
const {FullscreenStore, FullscreenGameDeck, FullscreenSettings} = fullscreenRoutes(FRONTEND_VERSION);
export default definePlugin(() => {
  const handles: { remove: () => void }[] = [{ remove: releaseAllCapture }, beginRpcLifetime(), installFrontendTelemetry(FRONTEND_VERSION)]; // removed in reverse: the capture listeners last
  try { handles.push({ remove: cxLookJoin(GD_LOOK_PLUGIN) }); } catch (e) { console.warn('[GameDeck] look', sanitizeFrontendError(e)); } registerTelemetrySource('input_bus', inputBusStatus);  // the console's shared look (palettes): one tag of its tokens per Steam window, left at the unload
  registerTelemetrySource('steam_store_menu', steamStoreMenuStatus);
  registerTelemetrySource('gamesource_discovery', discoveryDiagnosticStatus);
  registerTelemetrySource('quick_access_tab', quickAccessGameDeckStatus);
  registerTelemetrySource('steam_runtime_index',()=>{const rows=steamRuntimeIndexRows();return {count:rows.length,sample:rows.slice(0,120)};});
  try { routerHook.addRoute('/gamedeck', FullscreenGameDeck); handles.push({ remove: () => routerHook.removeRoute('/gamedeck') }); }
  catch (e) { console.warn('[GameDeck] library route', sanitizeFrontendError(e)); }
  try { routerHook.addRoute(GAMEDECK_STORE_ROUTE, FullscreenStore); handles.push({ remove: () => routerHook.removeRoute(GAMEDECK_STORE_ROUTE) }); } catch (e) { console.warn('[GameDeck] store route', sanitizeFrontendError(e)); }
  try { routerHook.addRoute(GAMEDECK_SETTINGS_ROUTE, FullscreenSettings); handles.push({ remove: () => routerHook.removeRoute(GAMEDECK_SETTINGS_ROUTE) }); } catch (e) { console.warn('[GameDeck] settings route', sanitizeFrontendError(e)); }
  // Each listener started on its own — one that throws no longer keeps the next ones from starting
  for (const [name, start] of [['launch modes', startLaunchModeListener], ['community sweep', startCommunityOrphanSweep], ['presence events', () => startPresenceEvents(FRONTEND_VERSION)],
    ['presence join', startPresenceJoin], ['borrowed identity', startBorrowedIdentity], ['prerequisite notice', startPrerequisiteNotice], ['player name', startPlayerName]] as [string, () => any][]) {
    try { handles.push(start()); } catch (e) { console.warn('[GameDeck] ' + name, sanitizeFrontendError(e)); }
  }
  try { handles.push(startTransferPush()); } catch (e) { console.warn('[GameDeck] transfer push', sanitizeFrontendError(e)); }
  try { handles.push(applySteamLibraryReturnKeeper()); } catch (e) { console.warn('[GameDeck] library return keeper', sanitizeFrontendError(e)); }
  try {
    routerHook.addGlobalComponent('gamedeck-ui-trace', UiTraceRealm);
    handles.push({ remove: () => routerHook.removeGlobalComponent('gamedeck-ui-trace') });
  } catch (e) { console.warn('[GameDeck] ui trace', sanitizeFrontendError(e)); }
  let dismounted = false;
  const keep = (h: any) => { if (!h) return; if (dismounted) { try { h.remove?.(); } catch {} } else handles.push(h); };
  try { keep(startCatalogCacheWarmup()); } catch (e) { console.warn('[GameDeck] catalogue warm-up', sanitizeFrontendError(e)); }
  try { keep(startSteamCatalogPopulationAgent()); } catch (e) { console.warn('[GameDeck] Steam population agent', sanitizeFrontendError(e)); } // durable outside Settings; backend checkpoint survives reloads
  try { startSteamGameCovers(); keep({ remove: stopSteamGameCovers }); } catch {} try { startArtworkFitPass(); keep({ remove: stopArtworkFitPass }); } catch {}  // Steam games Steam has no cover for; the pictures and icons GameDeck's shortcuts miss
  try { startDirectResumeAfterReload(); keep({ remove: stopDirectResumeAfterReload }); } catch {}  // Direct downloads a reload left without their link
  try { keep(startAccountSignInWatch()); } catch {}  // An Epic sign-in a game waits for, as a QR (core/accountSignIn)
  try { keep(startGameDeckAchievements()); } catch {} try { keep({ remove: startGameDeckStore() }); } catch {}  // GameDeckAchievements; GameDeck in the merged store (nova.stores)
  try { startProgressiveMediaPrefetch();startSteamPresentationAutoRepair();startDeferredSteamArtwork();handles.push(startGameActivity());handles.push({remove:()=>{stopSteamPresentationAutoRepair();stopDeferredSteamArtwork();stopUiActivityTracking();stopProgressiveMediaPrefetch();stopSteamArtworkSignaturePersistence();}}); kickSteamPresentationAutoRepair(); kickDeferredSteamArtwork(); } catch {}  // workers are explicitly stopped on plugin reload/update
  void (async () => {
    // get_settings is cheap once the backend runs; during bootstrap it is rejected with
    // « Backend GameDeck indisponible ». Retry briefly so user-disabled integrations are
    // never applied with defaults (≈30 s worst case, as before).
    const readSettings = (tries: number) => settingsWhenReady(async () => {
      const got = await rpcWithTimeout('get_settings', [], 10000);
      void rpcWithTimeout('set_ui_language', [lang], 10000).catch(() => {}); // The backend's messages follow Steam
      return got;
    }, { alive: () => !dismounted, tries, tell: (e) => console.error('[GameDeck] settings', sanitizeFrontendError(e)) });
    const st = await readSettings(7);
    if (dismounted) return;
    // Steam integrations follow their setting live. Toggling one in GameDeck applies
    // or removes it immediately (gamedeck-settings-changed) instead of asking for a reload.
    const integrations: SteamIntegration[] = [
      ['catalog_details_patch', (s) => s.catalog_details_patch !== false, applyCatalogAppDetailsPatch],
      ['steam_downloads_integration', (s) => s.steam_downloads_integration !== false, applySteamDownloadsPatch],
      ['steam_tile_badges', (s) => s.steam_tile_badges !== false, applyTileBadges],
      ['steam_native_v2', (s) => s.steam_native_v2 !== false, applySteamNativeV2Bridges],
      ['steam_native_tabs', (s) => !!s.steam_native_tabs, applyNativeCatalogTabs], ['steam_collections', (s) => !!s.steam_collections, () => applyCollectionsKeeper()], ['steam_placeholders_hidden', (s) => s.catalog_details_patch !== false, () => applyPlaceholderHider()], ['steam_names_restored', (s) => s.catalog_details_patch !== false, () => applyNameRestore()],  // Whatever the catalogue mode; Games to install out of Steam's « Tous les jeux »; the names an earlier version cut
      ['experimental_steam_store_menu', (s) => s.experimental_steam_store_menu === true, applyExperimentalSteamStoreMenu],
      ['quick_access_tab', (s) => s.quick_access_tab !== false, registerQuickAccessGameDeck],
    ];
    const live = integrationSync(integrations, (step, key, e) => console[step === 'init' ? 'error' : 'warn']('[GameDeck] Steam patch ' + step, key, sanitizeFrontendError(e)));
    const syncIntegrations = (s: any) => { if (!dismounted) live.sync(s); };
    if (st) syncIntegrations(st);
    else void readSettings(Infinity).then(syncIntegrations);  // Never with settings nobody gave: Steam's pages stay as they are until then
    const onSettings = (e: any) => syncIntegrations(e?.detail);
    window.addEventListener('gamedeck-settings-changed', onSettings);
    keep({ remove: () => { window.removeEventListener('gamedeck-settings-changed', onSettings); live.stop(); } });
    // suspend/resume recovery (moves, qBittorrent, downloads paused for a game) panel closed too.
    try { keep(startBackgroundResume()); } catch (e) { console.error('[GameDeck] resume', sanitizeFrontendError(e)); }
    // Notifications (transfers, « Télécharger quand dispo », MAJ) even with the panel closed.
    try { keep(startBackgroundNotifier()); } catch (e) { console.error('[GameDeck] notifier', sanitizeFrontendError(e)); }
    try { keep({ remove: registerPlaytimeListener() }); }
    catch (e) { console.error('[GameDeck] Steam patch init', sanitizeFrontendError(e)); }
  })();
  return {
    name: 'GameDeck', titleView: <QamTitle />,
    content: guarded(tr('panneau','panel'), <CxQamPanel><AccountSignInCard /><App frontendVersion={FRONTEND_VERSION} /></CxQamPanel>),   // the console's quick access look without the theme (the accent's focus, no forced capitals)
    icon: <FaShoppingBag />,  // The same bag as NovaHome's dock and Steam's rail, not ROMDeck's controller
    onDismount() {
      dismounted = true;
      stopTargetSmokePolling(); cancelSteamCatalogBulkOperation();   // « Alléger » records what it removed, then stops
      cancelPendingWebFocusRemount();
      for (const h of handles.splice(0).reverse()) {
        try { h.remove(); } catch {}
      } resetModuleState();   // The module stays in the browser after a reload; what it holds does not
    },
  };
});
