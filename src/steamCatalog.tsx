// GameDeck Steam catalogue public facade.
// Runtime code is split by responsibility to keep Steam app-details changes auditable.
export type { CatalogGame } from './steamCatalogState';
export {
  refreshCatalogCache,
  catalogSize,
  catalogByAppId,
  catalogByStoreAppId,
  getCatalogRows,
  runSteamShortcut,
  startCatalogCacheWarmup,
} from './steamCatalogState';
export { cleanupGameDeckShortcutIds } from './steamCatalogIdentity';
export { cleanupLegacyGameDeckShortcuts, relinkCatalogShortcuts } from './steamCatalogUpkeepOpen';
export {
  syncCatalogShortcut,
  syncCatalogToSteam,
  syncCollections,
  removeGameDeckCollections,
} from './steamCatalogSync';
export { applyCatalogAppDetailsPatch, registerPlaytimeListener } from './steamCatalogPatch';

export { kickDeferredSteamArtwork, startDeferredSteamArtwork, stopDeferredSteamArtwork } from './steamCatalogSyncFast';
export { kickSteamPresentationAutoRepair, startSteamPresentationAutoRepair, stopSteamPresentationAutoRepair } from './steamCatalogPresentationRepair';

export { stopSteamArtworkSignaturePersistence } from './steamCatalogArtwork';
