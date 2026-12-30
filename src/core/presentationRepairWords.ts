import { tr, said } from './i18n';

/** The line said after « Réappliquer noms + jaquettes à Steam » (catalogScreenStatus), in Steam's language. The
 *  English said « GameDeck stopped answering, stopped »: one « stopped » now. */
export function presentationRepairWords(sr: any) {
  const counts = [tr(`Noms ${sr?.names}/${sr?.total_names} · jaquettes ${sr?.artworks}/${sr?.total_artworks}`, `Names ${sr?.names}/${sr?.total_names} · covers ${sr?.artworks}/${sr?.total_artworks}`)];
  if (sr?.ok) return said.ok(counts[0]);
  const failed = sr?.failed || 0;
  counts.push(failed > 1 ? tr(`${failed} échecs`, `${failed} failures`) : tr(`${failed} échec`, `${failed} failure`));
  if (sr?.stopped === 'backend') counts.push(tr('Le Catalogue ne répond plus, arrêt', 'The Catalog no longer answers, stopped'));
  else if (sr?.stopped === 'network') counts.push(tr('pas d’accès aux images en ligne, arrêt', 'no access to the images online, stopped'));
  counts.push(tr('relancer garde les images déjà appliquées', 'running it again keeps the images already applied'));
  return said.warn(counts.join(' · '));
}
