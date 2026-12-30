import { useState } from 'react';
import { guarded } from '../components/errorBoundary';
import { FullscreenStoreSession } from './fullscreenStoreSession';
import { tr } from './i18n';
import { prepareRequestedStoreEntry } from './storeNavigation';
import { App } from '../lazyApp';

/** Separate route surfaces; the plugin panel remains registered by the entry point. */
export function fullscreenRoutes(frontendVersion: string) {
  return {
    FullscreenStore: () => guarded(tr('Catalogue plein écran','full-screen Catalog'), <FullscreenStoreSession frontendVersion={frontendVersion}/>),
    // One page of every game. « Tous les jeux du Catalogue » (34 500 games, 432 pages) beside the
    // Catalogue's rubric « Tous les jeux » (34 366, 955 pages) was two places for one thing, with two counts: the route a
    // notification of the Catalogue opens (ConsoleDeck's history) shows that rubric, installed games first.
    // The settings on their own page: the rail of their rubrics on the left (GAMEDECK_SETTINGS_ROUTE)
    FullscreenSettings: () => guarded(tr('Paramètres plein écran','full-screen Settings'), <App fullscreen initialView="settings" frontendVersion={frontendVersion}/>),
    FullscreenGameDeck: () => { useState(() => { prepareRequestedStoreEntry('catalog-alternative'); return true; }); return guarded(tr('Catalogue plein écran','full-screen Catalog'), <FullscreenStoreSession frontendVersion={frontendVersion}/>); },
  };
}
