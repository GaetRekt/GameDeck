/** What a source, a way of running a game, an event or an operation is called on the screen.
 * Their identifiers — « manifest-muifvxm2 », « native », « update-rollback » — stay what is stored and filtered on;
 * they were what the panel showed. */
import { tr } from './i18n';
export function providerLabel(id: unknown, providers?: readonly any[] | null): string {
  const key = String(id ?? '').trim();
  if (!key) return '';
  const known = (providers || []).find(p => String(p?.id ?? '') === key);
  const name = String(known?.name ?? '').trim();
  // An identifier GameDeck made up for a source nobody has named here: say what it is, not its letters.
  // The service behind the online catalog is never named on the screen
  if (/gamesourcehub|^gsh\b/i.test(name || key)) return tr('Catalogue en ligne', 'Online catalog');
  return name || (/^(manifest|auto|fed|gsh-store)-[a-z0-9]{6,}$/i.test(key) ? tr('Source de catalogue','Catalog source') : key);
}
const RUNNERS: Record<string, string> = { native: tr('Linux natif','Native Linux'), proton: 'Proton', wine: 'Wine', flatpak: 'Flatpak', umu: 'Proton (UMU)' };
export function runnerLabel(id: unknown): string {
  const key = String(id ?? '').trim() || 'native';
  return RUNNERS[key.toLowerCase()] || key;
}
const EVENTS: Record<string, string> = tr({
  install: 'Installation', update: 'Mise à jour', 'update-rollback': 'Retour à la version précédente', repair: 'Réparation', move: 'Déplacement',
  uninstall: 'Désinstallation', forget: 'Retiré de la liste', download: 'Téléchargement', torrent: 'Torrent', direct: 'Téléchargement direct', dependency: 'Composant',
  'dependency-update': 'Mise à jour d’un composant', 'dependency-repair': 'Réparation d’un composant', 'provider-install': 'Installation d’un fournisseur',
  'provider-rollback': 'Retour d’un fournisseur à sa version précédente', 'provider-uninstall': 'Désinstallation d’un fournisseur',
}, {
  install: 'Install', update: 'Update', 'update-rollback': 'Back to the previous version', repair: 'Repair', move: 'Move',
  uninstall: 'Uninstall', forget: 'Removed from the list', download: 'Download', torrent: 'Torrent', direct: 'Direct download', dependency: 'Component',
  'dependency-update': 'Component update', 'dependency-repair': 'Component repair', 'provider-install': 'Provider install',
  'provider-rollback': 'Provider back to its previous version', 'provider-uninstall': 'Provider uninstall',
});
export function eventLabel(id: unknown): string {
  const key = String(id ?? '').trim();
  return EVENTS[key] || key;
}
/** A row of two or three of Steam's buttons in the panel: they share its width instead of keeping their 160 px each
 * and leaving by the side (« Annuler » was cut in the operations centre). Only the side padding is reduced: Steam's
 * button gets its height from its 10 px above and below, and a shorthand made it half as tall (seen on the console). */
export const PANEL_ROW_BUTTON = { flex: '1 1 0', width: 'auto', minWidth: 0, paddingLeft: 8, paddingRight: 8, whiteSpace: 'normal' } as const;
