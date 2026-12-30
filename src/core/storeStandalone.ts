import { tr } from './i18n';
/**
 * What the Store says, and where a search goes, when GameSourceHub Discovery is not there.
 *
 * Reported from a console (GameDeck installed there without its sources): the search field
 * of « Découvrir » took « Stardew », showed « Retour à la découverte » and left the same shelf in place — the search
 * was armed for a service that was not answering, and nothing said so; « Catalogue autonome » did not say what was
 * missing nor where to set it; and a plugin whose backend had not started read « Discovery momentanément
 * indisponible », as if the network were the cause.
 */
export type DiscoveryState = boolean | null;

/** A search typed while Discovery does not answer is one of the local catalogue: that screen has the games. */
export function searchDestination(online: DiscoveryState): 'discovery' | 'local' {
  return online === false ? 'local' : 'discovery';
}

/** `silent`: the backend itself gave no answer to the question (call refused or lost), as opposed to « Discovery says no ». */
export function localStatus(online: DiscoveryState, standalone: boolean, silent: boolean): { title: string; body: string } {
  if (online === null) return { title: tr('Connexion au catalogue en ligne…','Connecting to the online catalog…'), body: tr('Le catalogue local reste accessible.','Your local catalog stays available.') };
  if (silent) return { title: tr('Le Catalogue ne répond pas','The Catalog is not answering'),
    body: tr('Le serveur du plugin ne répond pas sur cette console. Juste après une installation ou une mise à jour, attendre quelques secondes et réessayer ; sinon réinstaller le plugin depuis son paquet complet. « Diagnostic » donne le détail.','The plugin’s server is not answering on this console. Right after an install or an update, wait a few seconds and try again; otherwise reinstall the plugin from its full package. “Diagnostic” gives the details.') };
  if (standalone) return { title: tr('Catalogue autonome','Standalone catalog'),
    body: tr('Aucun catalogue en ligne n’est réglé sur cette console : indiquer son adresse dans Paramètres › « Catalogue en ligne », ou ajouter un catalogue avec « Ajouter une source ». Le catalogue local reste accessible.','No online catalog is set on this console: give its address in Settings › “Online catalog”, or add a catalog with “Add a source”. Your local catalog stays available.') };
  return { title: tr('Catalogue en ligne momentanément indisponible','Online catalog temporarily unavailable'), body: tr('Le catalogue local reste accessible.','Your local catalog stays available.') };
}

/** The local catalogue has nothing for what was typed: said with the words typed. */
export function emptyLocalResult(search: string): string {
  const query = String(search || '').trim().slice(0, 60);
  return query ? tr(`Aucun jeu ne correspond à « ${query} » dans le catalogue local. Vérifier l’orthographe, ou ajouter une source qui a ce jeu.`,`No game matches “${query}” in your local catalog. Check the spelling, or add a source that has this game.`) : tr('Aucun jeu pour ce filtre.','No game for this filter.');
}
