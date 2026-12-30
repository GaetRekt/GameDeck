import { installedOnText, tr, versionWords } from './i18n';

/** An installed game whose version nobody knows: said as it is, updated by hand only (core/updateByHand). A card without the
 * field says nothing of it, and a game Steam installs is Steam's to update. */
export const versionUnknown = (e: any): boolean => !!e?.installed && (e.installed_version !== undefined || !!e.update_unknown_version) && !versionWords(e.installed_version) && !e.steam_native_link && e.files_gone !== true && e.installation_state !== 'missing';

/** The state of a game in one line, the words of its card (« Installé », « Disponible »), its version and what is waiting. */
export function catalogGameState(entry: any): string {
  if (entry?.installed && (entry.files_gone === true || entry.installation_state === 'missing')) return tr('Fichiers introuvables', 'Files missing');   // storeSourceFacts.filesGone
  // a version only when it looks like one (« From 16.8 GB » is a size), else the day it was installed when known
  // never a raw build number (« 85615 », « 296.5968.49 »): the rule of storeSourceFacts.shownVersion (the shared module's
  // versions), written here since this module imports nothing else
  const said = entry?.installed ? versionWords(entry?.installed_version) : '';
  const version = said && !/\p{L}/u.test(said.replace(/^v(?=\d)/i, '')) && !/^\d{1,2}(?:\.\d{1,3}){1,3}[a-z]?$/i.test(said) ? '' : said;
  const parts = [entry?.installed ? (!version && installedOnText(entry?.installed_at)) || tr('Installé', 'Installed') : tr('Disponible', 'Available')];
  if (version) parts.push(`Version ${version}`); else if (versionUnknown(entry)) parts.push(tr('Version inconnue', 'Unknown version'));
  if (entry?.update_available) parts.push(tr('Mise à jour disponible', 'Update available'));
  else if (entry?.installed && entry?.update_declined) parts.push(tr(`Mise à jour ${entry.update_declined} écartée`, `Update ${entry.update_declined} set aside`));
  if (entry?.installation_state === 'offline') parts.push(tr('Disque débranché', 'Drive disconnected'));
  return parts.join(' · ');
}
