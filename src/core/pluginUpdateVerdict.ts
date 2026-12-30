import { said, tr } from './i18n';
/** What a check of the plugin's versions found, for the player. « Up to date » is said only of a version compared with a
 * published one: a stable channel that leaves the pre-versions out says how many wait there. */
export function updateVerdict(r: any): string {
  if (r?.update_available) return tr(`Nouvelle version ${r.latest?.version} disponible`, `New version ${r.latest?.version} available`);
  const n = Number(r?.prereleases_newer) || 0;
  if (n) return said.warn(tr(`Aucune ${r.latest ? 'nouvelle ' : ''}version stable · ${n} pré-version${n > 1 ? 's' : ''} : régler « Canal »`,
    `No ${r.latest ? 'new ' : ''}stable version · ${n} pre-version${n > 1 ? 's' : ''}: set “Channel”`));
  return r?.latest ? said.ok(tr('Le plugin est à jour', 'The plugin is up to date')) : said.warn(tr('Aucune version publiée dans ce dépôt', 'No version published in this repository'));
}
