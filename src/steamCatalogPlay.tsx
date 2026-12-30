import { withBoundary } from './components/errorBoundary';
import * as offers from './steamCatalogOffers';
import { tr } from './core/i18n';
export { CatalogPlayResolved } from './steamCatalogManagedPlay';
export { GameDeckPlayShell } from './steamCatalogShell';
// Components injected into Steam's app-details page are error-isolated: a GameDeck
// exception shows a one-line notice instead of blanking the Steam page.
export const CatalogPlay = withBoundary(tr('page du jeu','game page'), offers.CatalogPlay);
export const ExistingShortcutOffer = withBoundary('adoption', offers.ExistingShortcutOffer, true);
export const NativeSteamOffer = withBoundary('offre du Catalogue', offers.NativeSteamOffer, true);
export const UnavailableSteamOffer = withBoundary('surveillance de disponibilité', offers.UnavailableSteamOffer, true);
